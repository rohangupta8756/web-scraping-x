from typing import List
import numpy as np
from sentence_transformers import SentenceTransformer

class EmbeddingService:
    def __init__(self, model_name: str):
        # device auto-selects cpu unless CUDA available; keep CPU safe
        self.model = SentenceTransformer(model_name, device='cpu')

    def encode(self, texts: List[str]) -> np.ndarray:
        # returns L2-normalized vectors for cosine via Inner Product
        embs = self.model.encode(
            texts,
            batch_size=64,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )
        return embs
