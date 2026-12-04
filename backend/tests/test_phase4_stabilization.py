import io
import os
import zipfile
import tempfile
import pytest
from sqlalchemy.orm import Session

from app.repository.zip_handler import (
    safe_extract_zip,
    is_os_metadata_path,
    unwrap_single_root_directory,
)
from app.repository.file_scanner import (
    scan_repository,
    is_os_metadata,
    is_appledouble_file,
    is_binary_content,
)
from app.parsing.tree_sitter_parser import TreeSitterParser
from app.indexing.indexing_service import IndexingService
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.code_chunk import CodeChunk
from app.rag.query_processor import QueryProcessor
from app.rag.retrieval_service import RetrievalService
from app.rag.citation_service import CitationService
from app.rag.rag_models import ContextPackage, RetrievedChunk


def _create_sample_zip(entries: dict) -> io.BytesIO:
    """Helper to create an in-memory zip archive from dict of {path: content}."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, content in entries.items():
            if isinstance(content, str):
                zf.writestr(path, content.encode("utf-8"))
            else:
                zf.writestr(path, content)
    buf.seek(0)
    return buf


def test_zip_containing_macosx_excluded():
    """Test 1: ZIP containing __MACOSX directory has all metadata entries excluded."""
    zip_bytes = _create_sample_zip({
        "__MACOSX/._Main.java": b"\x00\x05\x16\x07Mac OS X",
        "__MACOSX/src/._Player.java": b"\x00\x05\x16\x07Mac OS X",
        "src/Main.java": "public class Main { public static void main(String[] args) {} }",
    })

    with tempfile.TemporaryDirectory() as dest:
        safe_extract_zip(zip_bytes, dest)
        extracted = []
        for root, dirs, files in os.walk(dest):
            for f in files:
                extracted.append(os.path.relpath(os.path.join(root, f), dest).replace("\\", "/"))

        assert "__MACOSX" not in str(extracted)
        assert not any(f.startswith("._") for f in extracted)
        assert "src/Main.java" in extracted


def test_zip_containing_ds_store_excluded():
    """Test 2: ZIP containing .DS_Store files are excluded."""
    zip_bytes = _create_sample_zip({
        ".DS_Store": b"\x00\x00\x00\x01Bud1",
        "src/.DS_Store": b"\x00\x00\x00\x01Bud1",
        "src/App.java": "public class App {}",
    })

    with tempfile.TemporaryDirectory() as dest:
        safe_extract_zip(zip_bytes, dest)
        extracted = []
        for root, dirs, files in os.walk(dest):
            for f in files:
                extracted.append(os.path.relpath(os.path.join(root, f), dest).replace("\\", "/"))

        assert not any(".DS_Store" in f for f in extracted)
        assert "src/App.java" in extracted


def test_zip_containing_appledouble_metadata_excluded():
    """Test 3: ZIP containing ._* AppleDouble files alongside real files are excluded."""
    zip_bytes = _create_sample_zip({
        "._README.md": b"\x00\x05\x16\x07AppleDoubleHeader",
        "._CarRacing.java": b"\x00\x05\x16\x07AppleDoubleHeader",
        "README.md": "# Car Racing Game",
        "src/CarRacing.java": "public class CarRacing {}",
    })

    with tempfile.TemporaryDirectory() as dest:
        safe_extract_zip(zip_bytes, dest)
        scanned, summary = scan_repository(dest)
        paths = [s.relative_path for s in scanned]

        assert not any(p.startswith("._") for p in paths)
        assert not any("/._" in p for p in paths)
        assert "README.md" in paths
        assert "src/CarRacing.java" in paths


def test_zip_containing_valid_java_source():
    """Test 4: Valid Java source file is detected as Java language with line counts."""
    java_code = (
        "package game;\n\n"
        "public class Vehicle {\n"
        "    private int speed;\n\n"
        "    public Vehicle(int speed) {\n"
        "        this.speed = speed;\n"
        "    }\n\n"
        "    public int getSpeed() {\n"
        "        return speed;\n"
        "    }\n"
        "}\n"
    )
    zip_bytes = _create_sample_zip({"src/Vehicle.java": java_code})

    with tempfile.TemporaryDirectory() as dest:
        safe_extract_zip(zip_bytes, dest)
        scanned, summary = scan_repository(dest)

        assert len(scanned) == 1
        assert scanned[0].language == "Java"
        assert scanned[0].extension == ".java"
        assert scanned[0].line_count >= 10


def test_zip_containing_nested_wrapper_directory():
    """Test 5: ZIP with unnecessary single root wrapper directory is unwrapped."""
    zip_bytes = _create_sample_zip({
        "my-outer-wrapper/src/App.java": "public class App {}",
        "my-outer-wrapper/README.md": "# Project Title",
    })

    with tempfile.TemporaryDirectory() as dest:
        safe_extract_zip(zip_bytes, dest)
        files = os.listdir(dest)
        # my-outer-wrapper should be unwrapped so src and README.md are at the root
        assert "src" in files
        assert "README.md" in files
        assert "my-outer-wrapper" not in files


def test_zip_containing_legitimate_hidden_configuration():
    """Test 6: Legitimate dotfiles (.gitignore, .gitattributes) are preserved and not excluded."""
    zip_bytes = _create_sample_zip({
        ".gitignore": "*.class\nbin/\n",
        ".gitattributes": "* text=auto\n",
        "src/Main.java": "public class Main {}",
    })

    with tempfile.TemporaryDirectory() as dest:
        safe_extract_zip(zip_bytes, dest)
        scanned, summary = scan_repository(dest)
        paths = [s.relative_path for s in scanned]

        assert ".gitignore" in paths
        assert ".gitattributes" in paths
        assert "src/Main.java" in paths


def test_binary_file_exclusion():
    """Test 7: Binary files (.class, .jar, and files with null bytes) are excluded from code catalog."""
    with tempfile.TemporaryDirectory() as dest:
        # Create a compiled .class file
        class_path = os.path.join(dest, "Main.class")
        with open(class_path, "wb") as f:
            f.write(b"\xca\xfe\xba\xbe\x00\x00\x00\x34")

        # Create a text-looking file with null byte
        corrupt_java = os.path.join(dest, "Corrupt.java")
        with open(corrupt_java, "wb") as f:
            f.write(b"public class Corrupt {\x00\x01\x02 }")

        # Create real java
        valid_java = os.path.join(dest, "Valid.java")
        with open(valid_java, "w") as f:
            f.write("public class Valid {}")

        scanned, summary = scan_repository(dest)
        paths = [s.relative_path for s in scanned]

        assert "Valid.java" in paths
        assert "Main.class" not in paths
        assert "Corrupt.java" not in paths


def test_correct_java_ast_extraction():
    """Test 8: TreeSitterParser extracts Java classes, methods, and constructors correctly."""
    java_code = (
        "package engine;\n"
        "import java.util.List;\n\n"
        "public class GameEngine {\n"
        "    public GameEngine() {}\n"
        "    public void start() {}\n"
        "    public void stop() {}\n"
        "}\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".java", delete=False) as tf:
        tf.write(java_code)
        tf_path = tf.name

    try:
        res = TreeSitterParser.parse_file(tf_path, "engine/GameEngine.java")
        assert res.parse_status == "PARSED"
        symbol_names = [s.name for s in res.symbols]
        assert "GameEngine" in symbol_names
        assert "start" in symbol_names
        assert "stop" in symbol_names
        types = [s.symbol_type for s in res.symbols]
        assert "class" in types
        assert "method" in types
        assert "constructor" in types
    finally:
        os.remove(tf_path)


def _get_or_create_user(db: Session):
    from app.models.user import User
    u = db.query(User).first()
    if not u:
        u = User(email="stabilization_test@codementor.ai", username="stabtest", hashed_password="dummyhash123456789")
        db.add(u)
        db.commit()
    return u


def test_chromadb_indexing_of_valid_source_only(db: Session):
    """Test 9: ChromaDB indexing only processes valid source files and ignores OS metadata."""
    user = _get_or_create_user(db)
    with tempfile.TemporaryDirectory() as temp_repo:
        # Valid source
        src_dir = os.path.join(temp_repo, "src")
        os.makedirs(src_dir, exist_ok=True)
        with open(os.path.join(src_dir, "Player.java"), "w") as f:
            f.write("package src;\npublic class Player {\n    public void move() {}\n}\n")

        # AppleDouble metadata file
        with open(os.path.join(src_dir, "._Player.java"), "wb") as f:
            f.write(b"\x00\x05\x16\x07Mac OS X AppleDouble")

        p = Project(
            user_id=user.id,
            name="Java Chroma Test",
            source_type="ZIP",
            local_path=temp_repo,
            status="READY",
        )
        db.add(p)
        db.commit()

        # Add records
        f_valid = RepositoryFile(
            project_id=p.id,
            file_path="src/Player.java",
            file_name="Player.java",
            file_extension=".java",
            language="Java",
            file_size_bytes=60,
            line_count=4,
            sha256_hash="validhash",
            is_indexed=False,
        )
        f_meta = RepositoryFile(
            project_id=p.id,
            file_path="src/._Player.java",
            file_name="._Player.java",
            file_extension=".java",
            language="Java",
            file_size_bytes=24,
            line_count=1,
            sha256_hash="metahash",
            is_indexed=False,
        )
        db.add_all([f_valid, f_meta])
        db.commit()

        service = IndexingService(db=db)
        job = service.create_indexing_job(p, user.id)
        res = service.run_indexing_pipeline(p.id, user.id, job.id, is_rebuild=True)

        assert res["status"] == "COMPLETED"
        assert res["processed_files"] == 1
        assert res["skipped_files"] == 1  # Metadata file skipped

        # Verify only valid chunk was added
        chunks = db.query(CodeChunk).filter(CodeChunk.project_id == p.id).all()
        assert len(chunks) >= 1
        for c in chunks:
            assert c.repository_file_id == f_valid.id


def test_rag_retrieval_after_indexing(db: Session):
    """Test 10: RAG retrieval successfully finds source chunks with similarity scores."""
    user = _get_or_create_user(db)
    with tempfile.TemporaryDirectory() as temp_repo:
        os.makedirs(os.path.join(temp_repo, "src"), exist_ok=True)
        with open(os.path.join(temp_repo, "src", "Car.java"), "w") as f:
            f.write("package src;\npublic class Car {\n    public void accelerate() {\n        this.speed += 10;\n    }\n}\n")

        p = Project(
            user_id=user.id,
            name="RAG Test Project",
            source_type="ZIP",
            local_path=temp_repo,
            status="READY",
        )
        db.add(p)
        db.commit()

        f_car = RepositoryFile(
            project_id=p.id,
            file_path="src/Car.java",
            file_name="Car.java",
            file_extension=".java",
            language="Java",
            file_size_bytes=100,
            line_count=6,
            sha256_hash="carhash",
            is_indexed=False,
        )
        db.add(f_car)
        db.commit()

        service = IndexingService(db=db)
        job = service.create_indexing_job(p, user.id)
        service.run_indexing_pipeline(p.id, user.id, job.id, is_rebuild=True)

        # Retrieve
        qp = QueryProcessor()
        pq = qp.process("accelerate speed")
        retriever = RetrievalService(db=db)
        results = retriever.retrieve(project=p, processed_query=pq, min_similarity=0.1)

        assert len(results) > 0
        assert results[0].file_path == "src/Car.java"
        assert "accelerate" in results[0].source_content


def test_citation_validation_with_context():
    """Test 11: CitationService validates authentic citations and matches context."""
    pkg = ContextPackage(
        project_id="test-proj",
        project_name="Test",
        question="How does car speed work?",
        sources=[
            RetrievedChunk(
                context_id=1,
                chunk_id="chunk_1",
                file_path="src/Car.java",
                start_line=1,
                end_line=10,
                language="java",
                primary_symbol="Car",
                source_content="public class Car { public void accelerate() {} }",
                similarity_score=0.9,
            )
        ],
        has_sufficient_evidence=True,
    )
    llm_text = "The car acceleration is defined in [Source 1], specifically inside `src/Car.java:L1-L10`."
    citation_svc = CitationService()
    citations = citation_svc.extract_and_validate_citations(llm_text, pkg)

    assert len(citations) == 1
    assert citations[0].file_path == "src/Car.java"
    assert citations[0].start_line == 1
    assert citations[0].end_line == 10


def test_indexing_failure_handling(db: Session):
    """Test 12: Indexing pipeline sets FAILED status when all files fail and project.is_indexed is False."""
    user = _get_or_create_user(db)
    p = Project(
        user_id=user.id,
        name="Failing Project",
        source_type="ZIP",
        local_path="/nonexistent/directory/vault",
        status="READY",
    )
    db.add(p)
    db.commit()

    f_missing = RepositoryFile(
        project_id=p.id,
        file_path="src/Ghost.java",
        file_name="Ghost.java",
        file_extension=".java",
        language="Java",
        file_size_bytes=100,
        line_count=5,
        sha256_hash="ghosthash",
        is_indexed=False,
    )
    db.add(f_missing)
    db.commit()

    service = IndexingService(db=db)
    job = service.create_indexing_job(p, user.id)
    res = service.run_indexing_pipeline(p.id, user.id, job.id, is_rebuild=True)

    db.refresh(p)
    db.refresh(job)

    assert res["status"] == "FAILED"
    assert job.status == "FAILED"
    assert p.is_indexed is False
