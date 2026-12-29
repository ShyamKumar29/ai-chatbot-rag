import csv
import os
import re

import docx
import numpy as np
import pdfplumber
import spacy
from PyPDF2 import PdfReader
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from transformers import AutoTokenizer


# --- Load models once ---
nlp = spacy.load("en_core_web_sm")
embedder = SentenceTransformer("models/sentence-transformer", device="cpu")


# ================================================================
# 🧹 CLEANING UTILITIES
# ================================================================
def clean_text(text: str) -> str:
    """Cleans raw extracted text by removing junk, line breaks, and extra spaces."""
    text = text.replace("\n", " ")
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"Page\s*\d+", "", text, flags=re.I)
    text = text.strip()
    return text


# ================================================================
# 📄 FILE TEXT EXTRACTION
# ================================================================
def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from PDF while preserving paragraph structure.
    Falls back to PyPDF2 if pdfplumber fails.
    """
    text = ""
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                content = page.extract_text()
                if content:
                    text += content + "\n\n"
    except Exception as e:
        print(f"[WARN] pdfplumber failed, falling back to PyPDF2: {e}")
        try:
            reader = PdfReader(file_path)
            for page in reader.pages:
                content = page.extract_text()
                if content:
                    text += content + "\n\n"
        except Exception as e2:
            print(f"[ERROR] Failed to read {file_path}: {e2}")
            return ""
    return text.strip()


def extract_text_from_docx(file_path: str) -> str:
    """Extract text from a DOCX file."""
    doc = docx.Document(file_path)
    text = "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
    return clean_text(text)


def extract_text_from_txt(file_path: str) -> str:
    """Extract text from a TXT file."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return clean_text(f.read())


def extract_text_from_csv(file_path: str) -> str:
    """Extract text from a CSV file."""
    text = ""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.reader(f)
        for row in reader:
            text += " ".join(row) + " "
    return clean_text(text)


def extract_text(file_path: str) -> str:
    """Auto-detect file type and extract text."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in [".docx", ".doc"]:
        return extract_text_from_docx(file_path)
    elif ext == ".txt":
        return extract_text_from_txt(file_path)
    elif ext == ".csv":
        return extract_text_from_csv(file_path)
    else:
        raise ValueError(f"❌ Unsupported file type: {ext}")


# ================================================================
# 🧠 SEMANTIC CHUNKING
# ================================================================
def semantic_paragraph_chunking(
    text: str,
    similarity_threshold: float = 0.58,
    min_chunk_len: int = 800,
    max_chunk_len: int = 2000
):
    """Chunk text semantically based on topic continuity."""
    # --- Sentence segmentation ---
    doc = nlp(text)
    sentences = [sent.text.strip() for sent in doc.sents if len(sent.text.strip()) > 0]
    if not sentences:
        return [text.strip()]

    # --- Sentence embeddings ---
    embeddings = embedder.encode(sentences, normalize_embeddings=True)

    # --- Group sentences by semantic similarity ---
    chunks, current_chunk = [], [sentences[0]]
    for i in range(1, len(sentences)):
        sim = cosine_similarity([embeddings[i - 1]], [embeddings[i]])[0][0]
        if sim < similarity_threshold:
            chunk_text = " ".join(current_chunk).strip()
            if len(chunk_text) >= min_chunk_len:
                chunks.append(chunk_text)
                current_chunk = [sentences[i]]
            else:
                current_chunk.append(sentences[i])
        else:
            current_chunk.append(sentences[i])

    if current_chunk:
        chunks.append(" ".join(current_chunk).strip())

    # --- Normalize chunk sizes ---
    normalized_chunks = []
    temp = ""
    for chunk in chunks:
        if len(temp) + len(chunk) < min_chunk_len:
            temp += " " + chunk
        else:
            normalized_chunks.append((temp + " " + chunk).strip())
            temp = ""
    if temp.strip():
        normalized_chunks.append(temp.strip())

    # --- Enforce max chunk length ---
    final_chunks = []
    for ch in normalized_chunks:
        while len(ch) > max_chunk_len:
            split_idx = ch[:max_chunk_len].rfind(".")
            if split_idx == -1:
                split_idx = max_chunk_len
            final_chunks.append(ch[:split_idx + 1].strip())
            ch = ch[split_idx + 1:]
        if ch.strip():
            final_chunks.append(ch.strip())

    return final_chunks

# ---------- FIXED CHUNKING ----------
def fixed_chunking(text: str, chunk_size: int = 200, overlap: int = 50):
    """
    Splits text into fixed-size overlapping chunks for embeddings or FAISS indexing.

    Args:
        text (str): Input text.
        chunk_size (int): Approximate number of words per chunk.
        overlap (int): Number of words overlapping between consecutive chunks.
    Returns:
        list[str]: List of clean text chunks.
    """
    words = text.split()
    chunks = []

    step = chunk_size - overlap
    for i in range(0, len(words), step):
        chunk = " ".join(words[i:i + chunk_size])
        chunks.append(chunk.strip())

    return [c for c in chunks if len(c) > 0]

#-------Policy Chunking-------------
def policy_chunking(text: str, max_chunk_words: int = 700, overlap_words: int = 80):
    """
    Splits a policy or procedure document into logical, section-aware chunks
    and extracts section titles for metadata.

    Returns:
        list[dict]: [{"section": str, "text": str}, ...]
    """

    # --- Normalize text ---
    text = text.replace("\r", "\n")
    text = re.sub(r"\n{2,}", "\n", text)  # collapse multiple newlines

    # --- Regex pattern to identify section titles ---
    # Matches patterns like:
    # "1.", "1.1", "Section A", "Policy Statement", "Purpose", "Scope", "Responsibilities"
    section_pattern = re.compile(
        r"(?:^|\n)\s*(?P<title>(?:Section\s+\w+|\d+(?:\.\d+)*\s+[A-Z][^\n:]+|[A-Z][A-Za-z\s]+:|Policy\s+Statement|Purpose|Scope|Responsibilities))",
        flags=re.IGNORECASE
    )

    matches = list(section_pattern.finditer(text))
    chunks_with_titles = []

    # --- Iterate over section titles ---
    for i, match in enumerate(matches):
        title = match.group("title").strip().rstrip(":")
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section_text = text[start:end].strip()

        # Skip empty sections
        if not section_text or len(section_text) < 50:
            continue

        # Split section text into manageable sub-chunks
        words = section_text.split()
        step = max_chunk_words - overlap_words

        for j in range(0, len(words), step):
            chunk_text = " ".join(words[j:j + max_chunk_words]).strip()
            if len(chunk_text.split()) >= 50:
                chunks_with_titles.append({
                    "section": title,
                    "text": chunk_text
                })

    # Fallback: if no matches found, treat as one big chunk
    if not chunks_with_titles:
        words = text.split()
        for i in range(0, len(words), max_chunk_words):
            chunk_text = " ".join(words[i:i + max_chunk_words]).strip()
            chunks_with_titles.append({
                "section": "General",
                "text": chunk_text
            })

    return chunks_with_titles



# Load Phi-2 tokenizer
# tokenizer = AutoTokenizer.from_pretrained("microsoft/phi-2")

def token_chunking(text: str, max_tokens: int = 1024, overlap_tokens: int = 128):
    """
    Split text into token-based chunks that are safe for Phi-2 4-bit quantized embeddings.

    Args:
        text (str): Input text
        max_tokens (int): Max tokens per chunk (<=2048 for Phi-2)
        overlap_tokens (int): Tokens to overlap between consecutive chunks
    Returns:
        list[str]: List of text chunks
    """
    tokens = tokenizer.encode(text)
    chunks = []
    step = max_tokens - overlap_tokens

    for i in range(0, len(tokens), step):
        chunk_tokens = tokens[i:i + max_tokens]
        chunk_text = tokenizer.decode(chunk_tokens)
        chunks.append(chunk_text.strip())

    return chunks

def safe_token_chunking(text: str, max_tokens: int = 1024, overlap_tokens: int = 128):
    """
    Splits text into token chunks guaranteed to be <= max_tokens for Phi-2.
    """
    # Encode once
    tokens = tokenizer.encode(text, add_special_tokens=False)
    chunks = []
    start = 0
    while start < len(tokens):
        end = start + max_tokens
        if end > len(tokens):
            end = len(tokens)
        chunk_tokens = tokens[start:end]

        # Sanity check
        if len(chunk_tokens) > max_tokens:
            chunk_tokens = chunk_tokens[:max_tokens]

        chunks.append(tokenizer.decode(chunk_tokens, clean_up_tokenization_spaces=True))
        start += max_tokens - overlap_tokens

    return chunks


# ================================================================
#       MASTER PIPELINE
# ================================================================
def process_document(file_path: str):
    """Unified pipeline: extract + clean + chunk any document."""
    text = extract_text(file_path)
    chunks = policy_chunking(text)
    return chunks

