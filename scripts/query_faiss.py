# scripts/query_faiss.py
import numpy as np, pandas as pd
from src.core.embeddings import EmbeddingService
from src.index.faiss_store import FaissStore
from src.config import EMBEDDING_MODEL_NAME, EMBEDDING_DIM, FAISS_INDEX_PATH, META_PATH

emb = EmbeddingService(EMBEDDING_MODEL_NAME)
store = FaissStore(EMBEDDING_DIM, FAISS_INDEX_PATH)
store.load_or_create()
q = "nifty50 market outlook intraday"
vq = emb.encode([q])
scores, idxs = store.search(vq.astype('float32'), k=5)
print("scores:", scores)
print("idxs:", idxs)
if idxs.size:
    if os.path.exists(META_PATH):
        meta = pd.read_parquet(META_PATH)
        print(meta.head())
