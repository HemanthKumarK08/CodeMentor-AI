import threading
import logging
import math
from typing import List, Optional
import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from app.core.config import settings

logger = logging.getLogger("codementor.indexing.embedding")


class EmbeddingService:
    """Thread-safe local embedding generation service using Sentence Transformers with MPS/CPU support."""
    _instance: Optional["EmbeddingService"] = None
    _lock = threading.Lock()

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self.dimension = settings.EMBEDDING_DIMENSION
        self.batch_size = settings.EMBEDDING_BATCH_SIZE
        self._model: Optional[SentenceTransformer] = None
        self._device: str = self._determine_device()
        self._init_lock = threading.Lock()

    def _determine_device(self) -> str:
        """Determines optimal compute device: Apple Silicon MPS if available, otherwise CPU."""
        if torch.backends.mps.is_available():
            try:
                # Test allocation on MPS device
                t = torch.zeros(1, device="mps")
                del t
                return "mps"
            except Exception as e:
                logger.warning(f"MPS available but failed test tensor allocation: {e}. Falling back to CPU.")
        return "cpu"

    @classmethod
    def get_instance(cls, model_name: Optional[str] = None) -> "EmbeddingService":
        """Singleton accessor ensuring only one copy of model weights resides in memory."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(model_name=model_name)
            return cls._instance

    def _load_model(self) -> SentenceTransformer:
        """Lazily loads SentenceTransformer model into memory."""
        if self._model is not None:
            return self._model

        with self._init_lock:
            if self._model is None:
                logger.info(f"Loading embedding model '{self.model_name}' on device '{self._device}'...")
                try:
                    self._model = SentenceTransformer(self.model_name, device=self._device)
                    # Verify model dimensionality
                    test_emb = self._model.encode(["test"], convert_to_numpy=True)
                    actual_dim = test_emb.shape[1]
                    self.dimension = actual_dim
                    logger.info(f"Embedding model '{self.model_name}' loaded successfully (dimension={actual_dim}).")
                except Exception as e:
                    if self._device != "cpu":
                        logger.warning(f"Failed to load model on '{self._device}': {e}. Retrying on CPU.")
                        self._device = "cpu"
                        self._model = SentenceTransformer(self.model_name, device="cpu")
                        self.dimension = self._model.encode(["test"]).shape[1]
                    else:
                        raise RuntimeError(f"Could not initialize embedding model '{self.model_name}': {e}") from e
        return self._model

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Encodes a list of text strings into normalized vector embeddings."""
        if not texts:
            return []

        model = self._load_model()
        cleaned_texts = [t.strip() if t.strip() else "empty_chunk" for t in texts]

        # Generate embeddings in batches
        embeddings = model.encode(
            cleaned_texts,
            batch_size=self.batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )

        results: List[List[float]] = []
        for vec in embeddings:
            # Validate finiteness and dimensionality
            if not np.all(np.isfinite(vec)):
                raise ValueError("Embedding vector contains non-finite (NaN or Inf) values.")
            results.append(vec.tolist())

        return results

    def embed_query(self, query: str) -> List[float]:
        """Generates embedding for a single search or retrieval query string."""
        vectors = self.embed_texts([query])
        return vectors[0] if vectors else []
