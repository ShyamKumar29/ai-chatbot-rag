from sentence_transformers import SentenceTransformer

class EmbeddingModel:
    def __init__(self):
        self.model = SentenceTransformer("models/sentence-transformer",device='cpu')

    def embed_texts(self, texts):
        return self.model.encode(texts, show_progress_bar=False)
