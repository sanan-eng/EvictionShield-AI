"""Lazy CPU embedding model shared by build and retrieval."""

import numpy as np


class BGE:
    """Small normalized embeddings; runtime can require an existing local cache."""

    model_id = "BAAI/bge-small-en-v1.5"

    def __init__(self, *, local_files_only: bool = False) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(
            self.model_id,
            device="cpu",
            trust_remote_code=False,
            local_files_only=local_files_only,
        )
        self.tokenizer = self.model.tokenizer

    def encode(self, texts: list[str]) -> np.ndarray:
        """Return normalized float vectors in bounded batches."""
        return np.asarray(
            self.model.encode(
                texts,
                batch_size=16,
                normalize_embeddings=True,
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )
