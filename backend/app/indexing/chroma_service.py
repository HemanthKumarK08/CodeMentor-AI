import os
import re
import logging
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings
from app.core.config import settings
from app.indexing.indexing_models import SemanticChunk

logger = logging.getLogger("codementor.indexing.chroma")


class ChromaService:
    """Manages persistent ChromaDB vector collections with project-level isolation."""

    def __init__(self, persist_dir: Optional[str] = None):
        self.persist_dir = persist_dir or settings.CHROMA_PERSIST_DIR
        os.makedirs(self.persist_dir, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=ChromaSettings(
                anonymized_telemetry=False,
                allow_reset=True,
            ),
        )

    def _get_collection_name(self, project_id: str) -> str:
        """Derives a valid, isolated ChromaDB collection identifier for a given project."""
        clean_id = re.sub(r"[^a-zA-Z0-9_-]", "", project_id.replace("-", ""))
        return f"project_{clean_id}"

    def get_or_create_collection(self, project_id: str):
        """Retrieves or creates a dedicated ChromaDB collection for the given project."""
        name = self._get_collection_name(project_id)
        metadata = {
            "project_id": str(project_id),
            "embedding_model": settings.EMBEDDING_MODEL_NAME,
        }
        return self._client.get_or_create_collection(
            name=name,
            metadata=metadata,
        )

    def upsert_chunks(
        self,
        project_id: str,
        chunks: List[SemanticChunk],
        embeddings: List[List[float]],
    ) -> int:
        """Upserts chunk vectors, text documents, and metadata into the project collection."""
        if not chunks:
            return 0

        if len(chunks) != len(embeddings):
            raise ValueError(f"Mismatch between chunks count ({len(chunks)}) and embeddings count ({len(embeddings)})")

        collection = self.get_or_create_collection(project_id)

        ids = [c.chunk_id for c in chunks]
        documents = [c.content for c in chunks]
        metadatas = [c.to_metadata() for c in chunks]

        # ChromaDB batch upsert
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

        return len(chunks)

    def delete_file_chunks(self, project_id: str, file_path: str) -> int:
        """Removes all vector embeddings associated with a specific file path from the project collection."""
        try:
            name = self._get_collection_name(project_id)
            collection = self._client.get_collection(name)
            # Find matching IDs by file_path
            existing = collection.get(where={"file_path": file_path})
            if existing and existing.get("ids"):
                collection.delete(ids=existing["ids"])
                return len(existing["ids"])
        except Exception as e:
            logger.debug(f"File chunks deletion check for '{file_path}': {e}")
        return 0

    def delete_project_collection(self, project_id: str) -> bool:
        """Permanently deletes the entire vector collection for a project."""
        name = self._get_collection_name(project_id)
        try:
            self._client.delete_collection(name=name)
            logger.info(f"Deleted ChromaDB collection '{name}' for project {project_id}.")
            return True
        except Exception as e:
            logger.debug(f"Collection '{name}' does not exist or already deleted: {e}")
            return False

    def count_vectors(self, project_id: str) -> int:
        """Returns the total number of indexed vectors stored for a project."""
        try:
            name = self._get_collection_name(project_id)
            collection = self._client.get_collection(name)
            return collection.count()
        except Exception:
            return 0

    def query_similar_chunks(
        self,
        project_id: str,
        query_embedding: List[float],
        n_results: int = 5,
        where_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Queries the project collection for chunks most semantically similar to query_embedding."""
        try:
            name = self._get_collection_name(project_id)
            collection = self._client.get_collection(name)
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=min(n_results, max(1, collection.count())),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )

            matches = []
            if results and results.get("ids") and results["ids"][0]:
                for idx in range(len(results["ids"][0])):
                    matches.append({
                        "chunk_id": results["ids"][0][idx],
                        "document": results["documents"][0][idx] if results.get("documents") else "",
                        "metadata": results["metadatas"][0][idx] if results.get("metadatas") else {},
                        "distance": results["distances"][0][idx] if results.get("distances") else 0.0,
                    })
            return matches
        except Exception as e:
            logger.error(f"Failed to query vectors for project {project_id}: {e}")
            return []

    def check_health(self) -> Dict[str, Any]:
        """Verifies ChromaDB connectivity and returns collection counts."""
        try:
            collections = self._client.list_collections()
            return {
                "status": "healthy",
                "collections_count": len(collections),
                "persist_dir": self.persist_dir,
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "persist_dir": self.persist_dir,
            }
