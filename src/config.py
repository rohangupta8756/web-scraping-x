import os

# Redis
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_QUEUE = os.getenv("REDIS_QUEUE", "tweets_queue")

# Embeddings
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "sentence-transformers/all-MiniLM-L6-v2")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "384"))  # all-MiniLM-L6-v2 dim

# Storage
DATA_DIR = os.getenv("DATA_DIR", "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
INDEX_DIR = os.path.join(DATA_DIR, "index")
PARQUET_PATH = os.path.join(DATA_DIR, "parquet", "tweets.parquet")
META_PATH = os.path.join(INDEX_DIR, "meta.parquet")  # compact searchable meta
FAISS_INDEX_PATH = os.path.join(INDEX_DIR, "faiss.index")

# Indexing
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "64"))
FLUSH_EVERY = int(os.getenv("FLUSH_EVERY", "200"))  # add to index every N items or on timer
MIN_FLUSH_SECS = int(os.getenv("MIN_FLUSH_SECS", "10"))

os.makedirs(os.path.join(DATA_DIR, "parquet"), exist_ok=True)
os.makedirs(INDEX_DIR, exist_ok=True)
