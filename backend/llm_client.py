# # app/llm_client.py
# import requests
# from typing import List, Dict

# # Ideally, import from a config file or environment variable
# OLLAMA_URL = "http://localhost:11434"


# class LLMClient:
#     """Client for interacting with a local Ollama model via HTTP."""

#     def __init__(self, model: str = "llama3"):
#         self.model = model

#     def generate(self, prompt: str, max_tokens: int = 512, temperature: float = 0.2) -> str:
#         """Call local Ollama HTTP generate endpoint and return generated text."""
#         url = f"{OLLAMA_URL}/api/generate"
#         payload = {
#             "model": self.model,
#             "prompt": prompt,
#             "max_new_tokens": max_tokens,
#             "temperature": temperature,
#         }

#         try:
#             resp = requests.post(url, json=payload, timeout=60)
#             resp.raise_for_status()
#             data = resp.json()

#             # Ollama sometimes streams tokens; sometimes returns single JSON
#             if isinstance(data, dict) and "text" in data:
#                 return data["text"]

#             # fallback for streaming chunked responses
#             if isinstance(data, list):
#                 parts = [item.get("text", "") for item in data if isinstance(item, dict)]
#                 return "".join(parts)

#             # fallback to raw data
#             return str(data)

#         except Exception as e:
#             return f"[LLM Error] {e}"


# def build_prompt(question: str, context_chunks: List[Dict], max_context_chars: int = 3000) -> str:
#     """Build a prompt that provides retrieved context and user question.

#     Args:
#         question: The user's question.
#         context_chunks: A list of dicts, each with at least {"text": "...", "chunk_id": "..."}.
#         max_context_chars: Maximum total length of concatenated context text.

#     Returns:
#         A prompt string to be passed to the model.
#     """
#     header = (
#         "You are a helpful assistant that answers questions using ONLY the provided context.\n"
#         "If the answer is not contained in the context, say:\n"
#         "'I don't know based on the provided documents.'\n"
#         "Keep answers concise and cite the source chunk IDs when relevant.\n\n"
#     )

#     # Concatenate context chunks with identifiers
#     ctx_texts = []
#     total_chars = 0
#     for i, md in enumerate(context_chunks):
#         text = md.get("text", "")
#         chunk_id = md.get("chunk_id", f"chunk_{i}")
#         addition = f"[Chunk {chunk_id}] {text}\n\n"

#         # Stop if adding this chunk would exceed max_context_chars
#         if total_chars + len(addition) > max_context_chars:
#             break

#         ctx_texts.append(addition)
#         total_chars += len(addition)

#     context_block = "\n".join(ctx_texts)
#     question_block = f"QUESTION: {question}\n\nAnswer:"

#     return f"{header}CONTEXT:\n{context_block}\n{question_block}"

from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch

class Phi2Client:
    def __init__(self):
        model_name = "models/phi-2-4bit"
        try:
            print("🧠 Loading Phi-2 model (CPU-optimized)…")

            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)

            # Load model safely for CPU
            self.model = AutoModelForCausalLM.from_pretrained(
                model_name,
                torch_dtype=torch.float32,
                low_cpu_mem_usage=True,
                device_map="auto"
            )

            # ✅ Remove `device` argument — let pipeline detect automatically
            self.pipe = pipeline(
                "text-generation",
                model=self.model,
                tokenizer=self.tokenizer,
                max_new_tokens=200,
                temperature=0.6,
                do_sample=False,
                repetition_penalty=1.2
            )

            print("✅ Phi-2 loaded in CPU mode successfully.")

        except Exception as e:
            print(f"⚠️ Failed to load Phi-2: {e}")
            self.pipe = None

    def generate_answer(self, query: str, context: str):
        """Generate a short answer using Phi-2 based only on given context."""
        prompt = (
            "You are an AI assistant that answers questions using ONLY the provided PDF context.\n"
            "Rules to follow:\n"
            "1. Use only the context from the uploaded documents to answer the question.\n"
            "2. Do NOT make up any information.\n"
            "3. Keep answers concise, clear, and relevant.\n"
            f"CONTEXT:\n{context}\n\n"
            f"QUESTION:\n{query}\n\n"
            "ANSWER:"
        )
        result = self.pipe(prompt)
        return result[0]["generated_text"].split("ANSWER:")[-1].strip()

# from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline, BitsAndBytesConfig
# import torch

# class Llama3Client:
#     def __init__(self):
#         model_name = "meta-llama/Meta-Llama-3-8B-Instruct"  # ✅ or any 4-bit quantized variant
#         try:
#             print("🧠 Loading LLaMA 3 (4-bit quantized)…")

#             # Configure 4-bit quantization with bitsandbytes
#             bnb_config = BitsAndBytesConfig(
#                 load_in_4bit=True,
#                 bnb_4bit_use_double_quant=True,
#                 bnb_4bit_quant_type="nf4",
#                 bnb_4bit_compute_dtype=torch.float16,
#             )

#             # Load tokenizer
#             self.tokenizer = AutoTokenizer.from_pretrained(model_name)

#             # Load model with quantization config
#             self.model = AutoModelForCausalLM.from_pretrained(
#                 model_name,
#                 quantization_config=bnb_config,
#                 device_map="auto",  # uses GPU if available, else CPU
#             )

#             # Build pipeline
#             self.pipe = pipeline(
#                 "text-generation",
#                 model=self.model,
#                 tokenizer=self.tokenizer,
#                 max_new_tokens=250,
#                 temperature=0.6,
#                 top_p=0.9,
#                 repetition_penalty=1.15,
#                 do_sample=True,
#             )

#             print("✅ LLaMA 3 4-bit model loaded successfully.")

#         except Exception as e:
#             print(f"⚠️ Failed to load LLaMA 3 4-bit: {e}")
#             self.pipe = None

#     def generate_answer(self, query: str, context: str):
#         """Generate a concise answer using LLaMA 3 based on provided context."""
#         if self.pipe is None:
#             return "Model not initialized properly."

#         prompt = (
#             "You are a helpful assistant that answers questions using ONLY the provided context.\n"
#             "If the answer is not in the context, respond with:\n"
#             "'I don't know based on the provided documents.'\n"
#             "Keep the answer concise and cite source chunk IDs when relevant.\n\n"
#             f"CONTEXT:\n{context}\n\n"
#             f"QUESTION:\n{query}\n\n"
#             "ANSWER:"
#         )

#         result = self.pipe(prompt)
#         return result[0]["generated_text"].split("ANSWER:")[-1].strip()

# from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
# import torch

# class MistralClient:
#     def __init__(self):
#         model_name = "mistralai/Mistral-7B-Instruct-v0.2"
#         print("🧠 Loading Mistral-7B (4-bit quantized with bitsandbytes)…")

#         # Load tokenizer
#         self.tokenizer = AutoTokenizer.from_pretrained(model_name)

#         # Load model in 4-bit quantization
#         self.model = AutoModelForCausalLM.from_pretrained(
#             model_name,
#             device_map="auto",
#             torch_dtype=torch.float16,
#             load_in_4bit=True,           # ✅ Quantize to 4-bit
#             bnb_4bit_compute_dtype=torch.float16,
#             bnb_4bit_use_double_quant=True,
#             bnb_4bit_quant_type="nf4",   # NormalFloat4 — most stable
#         )

#         # Build pipeline
#         self.pipe = pipeline(
#             "text-generation",
#             model=self.model,
#             tokenizer=self.tokenizer,
#             max_new_tokens=200,
#             temperature=0.6,
#             top_p=0.9,
#             repetition_penalty=1.1,
#         )

#         print("✅ Mistral-7B loaded successfully in 4-bit mode.")

#     def generate_answer(self, query: str, context: str):
#         """Generate an answer using Mistral 7B with given context."""
#         prompt = (
#             "You are a helpful assistant. Use ONLY the provided context to answer.\n"
#             "If the context lacks the answer, say: "
#             "'I don't know based on the provided documents.'\n\n"
#             f"CONTEXT:\n{context}\n\n"
#             f"QUESTION:\n{query}\n\nANSWER:"
#         )

#         result = self.pipe(prompt)[0]["generated_text"]
#         return result.split("ANSWER:")[-1].strip()

# from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
# import torch

# class MistralClient:
#     def __init__(self, model_path="models/mistral-7b-4bit"):
#         """
#         Load locally saved Mistral 7B 4-bit quantized model for text generation.
#         """
#         try:
#             print(f"🔹 Loading local Mistral model from {model_path}...")

#             # Load tokenizer + model from local directory
#             self.tokenizer = AutoTokenizer.from_pretrained(model_path)
#             self.model = AutoModelForCausalLM.from_pretrained(
#                 model_path,
#                 device_map="auto",     # Auto-select CPU
#                 torch_dtype=torch.float32
#             )

#             # Create a text-generation pipeline
#             self.pipe = pipeline(
#                 "text-generation",
#                 model=self.model,
#                 tokenizer=self.tokenizer,
#                 max_new_tokens=200,
#                 temperature=0.6,
#                 do_sample=False,
#                 repetition_penalty=1.2
#             )

#             print("✅ Local Mistral model loaded successfully.\n")

#         except Exception as e:
#             print(f"⚠️ Failed to load local Mistral model: {e}")
#             self.pipe = None

#     def generate_answer(self, query: str, context: str):
#         """
#         Generate a short answer using the local Mistral model based on context.
#         """
#         prompt = (
#             "You are a helpful assistant that answers questions using ONLY the provided context.\n"
#             "If the answer is not in the context, say:\n"
#             "'I don't know based on the provided documents.'\n"
#             "Keep answers relevant and brief .\n\n"
#             f"CONTEXT:\n{context}\n\n"
#             f"QUESTION:\n{query}\n\n"
#             "ANSWER:"
#         )

#         result = self.pipe(prompt)
#         return result[0]["generated_text"].split("ANSWER:")[-1].strip()


