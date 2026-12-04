import os
import shutil
import tempfile
import pytest
from app.indexing.embedding_service import EmbeddingService
from app.indexing.chroma_service import ChromaService
from app.indexing.indexing_models import SemanticChunk


@pytest.fixture
def temp_chroma():
    temp_dir = tempfile.mkdtemp(prefix="codementor_test_chroma_")
    cs = ChromaService(persist_dir=temp_dir)
    yield cs
    shutil.rmtree(temp_dir, ignore_errors=True)


def test_embedding_service_singleton_and_dimensions():
    service = EmbeddingService.get_instance()
    texts = ["def compute(): return 42", "class AuthService: pass"]
    embeddings = service.embed_texts(texts)

    assert len(embeddings) == 2
    assert len(embeddings[0]) == 384
    assert len(embeddings[1]) == 384


def test_chroma_service_upsert_count_query_and_delete(temp_chroma: ChromaService):
    project_id = "test-proj-001"

    chunk1 = SemanticChunk.create(
        project_id=project_id,
        file_path="src/main.py",
        language="python",
        start_line=1,
        end_line=15,
        content="def start_server():\n    print('Server started on 8000')\n",
        source_hash="hash_main",
        chunking_strategy="ast_symbol",
        embedding_model="all-MiniLM-L6-v2",
        symbol_name="start_server",
        symbol_type="function",
    )

    chunk2 = SemanticChunk.create(
        project_id=project_id,
        file_path="src/db.py",
        language="python",
        start_line=1,
        end_line=20,
        content="class DatabaseConnection:\n    def connect(self): pass\n",
        source_hash="hash_db",
        chunking_strategy="ast_symbol",
        embedding_model="all-MiniLM-L6-v2",
        symbol_name="DatabaseConnection",
        symbol_type="class",
    )

    emb_service = EmbeddingService.get_instance()
    vectors = emb_service.embed_texts([chunk1.content, chunk2.content])

    # 1. Upsert
    upserted = temp_chroma.upsert_chunks(project_id, [chunk1, chunk2], vectors)
    assert upserted == 2

    # 2. Count
    assert temp_chroma.count_vectors(project_id) == 2

    # 3. Query
    query_vec = emb_service.embed_query("how to start the server")
    results = temp_chroma.query_similar_chunks(project_id, query_vec, n_results=1)
    assert len(results) == 1
    assert results[0]["metadata"]["symbol_name"] == "start_server"

    # 4. Delete file chunks
    deleted_count = temp_chroma.delete_file_chunks(project_id, "src/db.py")
    assert deleted_count == 1
    assert temp_chroma.count_vectors(project_id) == 1

    # 5. Delete project collection
    temp_chroma.delete_project_collection(project_id)
    assert temp_chroma.count_vectors(project_id) == 0


def test_chroma_project_isolation(temp_chroma: ChromaService):
    emb_service = EmbeddingService.get_instance()

    # User A's project
    chunk_a = SemanticChunk.create(
        project_id="proj_A",
        file_path="secret_a.py",
        language="python",
        start_line=1,
        end_line=5,
        content="def secret_algo_a(): pass",
        source_hash="hash_a",
        chunking_strategy="ast_symbol",
        embedding_model="all-MiniLM-L6-v2",
        symbol_name="secret_algo_a",
    )
    vec_a = emb_service.embed_texts([chunk_a.content])
    temp_chroma.upsert_chunks("proj_A", [chunk_a], vec_a)

    # User B's project
    chunk_b = SemanticChunk.create(
        project_id="proj_B",
        file_path="secret_b.py",
        language="python",
        start_line=1,
        end_line=5,
        content="def secret_algo_b(): pass",
        source_hash="hash_b",
        chunking_strategy="ast_symbol",
        embedding_model="all-MiniLM-L6-v2",
        symbol_name="secret_algo_b",
    )
    vec_b = emb_service.embed_texts([chunk_b.content])
    temp_chroma.upsert_chunks("proj_B", [chunk_b], vec_b)

    # Query project B for project A's content: must return 0 matches from project A!
    res_b = temp_chroma.query_similar_chunks("proj_B", vec_a[0], n_results=5)
    for match in res_b:
        assert match["metadata"]["project_id"] == "proj_B"
        assert "secret_algo_a" not in match["document"]

    temp_chroma.delete_project_collection("proj_A")
    temp_chroma.delete_project_collection("proj_B")
