from app.rag.citation_service import CitationService
from app.rag.rag_models import RetrievedChunk, ContextPackage


def test_citation_service_extracts_and_validates():
    service = CitationService()

    chunk1 = RetrievedChunk(
        context_id=1,
        chunk_id="chunk-1",
        file_path="app/core/security.py",
        start_line=20,
        end_line=45,
        language="python",
        primary_symbol="verify_password",
        symbol_type="function",
        source_content="def verify_password(plain, hashed):\n    return pwd_context.verify(plain, hashed)\n",
        similarity_score=0.92,
    )
    chunk2 = RetrievedChunk(
        context_id=2,
        chunk_id="chunk-2",
        file_path="app/api/auth.py",
        start_line=10,
        end_line=30,
        language="python",
        primary_symbol="login",
        symbol_type="function",
        source_content="def login(credentials):\n    user = authenticate(credentials)\n    return user\n",
        similarity_score=0.88,
    )

    pkg = ContextPackage(
        project_id="proj-test",
        project_name="Test Project",
        question="How does authentication work?",
        sources=[chunk1, chunk2],
        formatted_context_str="dummy",
        has_sufficient_evidence=True,
    )

    # Response with valid citation [Source 1], [Source 2], and hallucinated [Source 99]
    response_text = (
        "Authentication uses password verification in [Source 1] and the login endpoint defined in [Source 2]. "
        "Also check [Source 99] which does not exist."
    )

    citations = service.extract_and_validate_citations(response_text, pkg)

    assert len(citations) == 2
    assert citations[0].citation_id == 1
    assert citations[0].file_path == "app/core/security.py"
    assert citations[0].start_line == 20
    assert citations[0].end_line == 45
    assert citations[0].symbol_name == "verify_password"

    assert citations[1].citation_id == 2
    assert citations[1].file_path == "app/api/auth.py"
    assert citations[1].symbol_name == "login"

    # [Source 99] MUST be rejected
    assert not any(c.citation_id == 99 for c in citations)


def test_citation_service_fallback_by_file_path():
    service = CitationService()

    chunk1 = RetrievedChunk(
        context_id=1,
        chunk_id="chunk-1",
        file_path="db/schema.sql",
        start_line=1,
        end_line=25,
        language="sql",
        primary_symbol="CREATE TABLE users",
        symbol_type="table",
        source_content="CREATE TABLE users (id INT PRIMARY KEY);\n",
        similarity_score=0.95,
    )

    pkg = ContextPackage(
        project_id="proj-test",
        project_name="Test Project",
        question="Explain the database schema.",
        sources=[chunk1],
        formatted_context_str="dummy",
        has_sufficient_evidence=True,
    )

    # Response mentions the file name directly without bracketed [Source 1]
    response_text = "The user table is defined in db/schema.sql with an integer primary key."

    citations = service.extract_and_validate_citations(response_text, pkg)
    assert len(citations) == 1
    assert citations[0].citation_id == 1
    assert citations[0].file_path == "db/schema.sql"
