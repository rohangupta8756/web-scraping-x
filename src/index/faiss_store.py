import os
import numpy as np
try:
    import faiss
except Exception:
    faiss = None

class FaissStore:
    """Simple cosine-similarity index using normalized vectors + IndexFlatIP."""
    def __init__(self, dim: int, path: str):
        self.dim = dim
        self.path = path
        self.index = None

    def load_or_create(self):
        if faiss is None:
            raise RuntimeError('faiss not installed. Install faiss-cpu.')
        if os.path.exists(self.path):
            self.index = faiss.read_index(self.path)
            if getattr(self.index, 'd', None) != self.dim:
                # rebuild to correct dim
                self.index = faiss.IndexFlatIP(self.dim)
        else:
            self.index = faiss.IndexFlatIP(self.dim)

    def add(self, vectors: np.ndarray):
        if vectors.size == 0:
            return
        if self.index is None:
            raise RuntimeError('Index not initialized. Call load_or_create() first.')
        arr = np.asarray(vectors, dtype='float32')
        self.index.add(arr)

    def save(self, tmp_suffix: str = '.tmp'):
        if self.index is None:
            return
        tmp = self.path + tmp_suffix
        faiss.write_index(self.index, tmp)
        os.replace(tmp, self.path)

    def search(self, query_vectors: np.ndarray, k: int = 10):
        if self.index is None:
            raise RuntimeError('Index not initialized. Call load_or_create() first.')
        q = np.asarray(query_vectors, dtype='float32')
        scores, idxs = self.index.search(q, k)
        return scores, idxs
