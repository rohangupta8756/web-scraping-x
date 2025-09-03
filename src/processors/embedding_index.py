import os
import numpy as np
try:
    from annoy import AnnoyIndex
    _HAS_ANNOY = True
except Exception:
    AnnoyIndex = None
    _HAS_ANNOY = False

# sklearn fallback
try:
    from sklearn.neighbors import NearestNeighbors
    _HAS_SKLEARN = True
except Exception:
    NearestNeighbors = None
    _HAS_SKLEARN = False

INDEX_PATH = os.getenv('ANNOY_INDEX_PATH', 'data/annoy_index.ann')
VECTOR_DIM = int(os.getenv('EMBED_DIM', '384'))  # default for all-MiniLM-L6-v2

class EmbeddingIndex:
    """Embedding index with two modes:
    - If annoy is installed, use Annoy for efficient ANN queries.
    - Otherwise, use sklearn NearestNeighbors brute-force (cosine) as a fallback.
    This class stores vectors in memory for the sklearn case; for annoy it uses disk-based index.
    """
    def __init__(self, dim=VECTOR_DIM, n_trees=10):
        self.dim = dim
        self.n_trees = n_trees
        self._use_annoy = _HAS_ANNOY
        self._use_sklearn = _HAS_SKLEARN
        self._ann = None
        self._sk = None
        self._vectors = []  # for sklearn: list of vectors
        self._ids = []      # parallel ids
        if self._use_annoy:
            try:
                self._ann = AnnoyIndex(self.dim, 'angular')
                if os.path.exists(INDEX_PATH):
                    self._ann.load(INDEX_PATH)
            except Exception:
                self._ann = AnnoyIndex(self.dim, 'angular')

    def add_vector(self, idx: int, vector):
        if self._use_annoy and self._ann is not None:
            try:
                self._ann.add_item(int(idx), vector)
            except Exception:
                # fallback to storing in-memory
                self._vectors.append(vector)
                self._ids.append(int(idx))
        else:
            self._vectors.append(vector)
            self._ids.append(int(idx))

    def build(self):
        if self._use_annoy and self._ann is not None:
            try:
                self._ann.build(self.n_trees)
                self._ann.save(INDEX_PATH)
            except Exception:
                pass
        elif self._use_sklearn:
            if len(self._vectors) == 0:
                return
            X = np.vstack(self._vectors)
            # use cosine distance via metric='cosine', algorithm='brute'
            self._sk = NearestNeighbors(n_neighbors=10, algorithm='brute', metric='cosine')
            self._sk.fit(X)

    def query(self, vector, n=10):
        if self._use_annoy and self._ann is not None:
            try:
                ids, dists = self._ann.get_nns_by_vector(vector, n, include_distances=True)
                return list(zip(ids, dists))
            except Exception:
                return []
        if self._use_sklearn and self._sk is not None:
            import numpy as _np
            if len(self._vectors) == 0:
                return []
            dists, idxs = self._sk.kneighbors(_np.asarray(vector).reshape(1, -1),
                                               n_neighbors=min(n, len(self._vectors)))
            idxs = idxs[0].tolist()
            dists = dists[0].tolist()
            return [(self._ids[i], float(dists[j])) for j, i in enumerate(idxs)]
        return []
