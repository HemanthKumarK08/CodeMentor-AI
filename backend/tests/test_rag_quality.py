import pytest
from unittest.mock import MagicMock
from app.rag.query_processor import QueryProcessor
from app.rag.rag_models import RetrievedChunk, ContextPackage
from app.rag.rag_service import RAGService
from app.rag.citation_service import CitationService
from app.models.project import Project


def test_query_intent_classification():
    qp = QueryProcessor(embedding_service=MagicMock(embed_query=lambda q: [0.1] * 384))

    # Project overview queries
    q1 = qp.process("Explain this project")
    assert q1.query_intent == "PROJECT_OVERVIEW"

    q2 = qp.process("What does this application do?")
    assert q2.query_intent == "PROJECT_OVERVIEW"

    q3 = qp.process("Give me an architecture overview of the system")
    assert q3.query_intent == "PROJECT_OVERVIEW"

    # Entry point queries
    q4 = qp.process("Where is the entry point?")
    assert q4.query_intent == "ENTRY_POINT"

    q5 = qp.process("Where does execution start?")
    assert q5.query_intent == "ENTRY_POINT"

    q6 = qp.process("Where is the main method?")
    assert q6.query_intent == "ENTRY_POINT"

    # Component specific queries
    q7 = qp.process("How does PlayerCar interact with CollisionManager?")
    assert q7.query_intent == "COMPONENT_SPECIFIC"
    assert "PlayerCar" in q7.extracted_identifiers
    assert "CollisionManager" in q7.extracted_identifiers


def test_rag_service_fallback_overview_synthesis():
    """Verify fallback synthesis produces structured architectural overview with verified citations."""
    mock_db = MagicMock()
    mock_llm = MagicMock()
    mock_llm.generate_response.side_effect = Exception("API rate limit exceeded")

    service = RAGService(
        db=mock_db,
        llm_provider=mock_llm,
        query_processor=QueryProcessor(embedding_service=MagicMock(embed_query=lambda q: [0.1] * 384)),
        citation_service=CitationService(),
    )

    project = Project(id="proj-123", name="TestRacingGame", local_path="/tmp/fake")

    # Mock retrieval to return entry, ui, engine, model chunks
    chunks = [
        RetrievedChunk(
            context_id=1,
            chunk_id="c1",
            file_path="src/main/Main.java",
            start_line=1,
            end_line=20,
            language="java",
            primary_symbol="Main.main",
            symbol_type="entry_point",
            source_content="public class Main { public static void main(String[] args) {} }",
            similarity_score=1.0,
            retrieval_method="entry_point",
        ),
        RetrievedChunk(
            context_id=2,
            chunk_id="c2",
            file_path="src/ui/GamePanel.java",
            start_line=1,
            end_line=50,
            language="java",
            primary_symbol="GamePanel",
            symbol_type="class",
            source_content="public class GamePanel extends JPanel { private PlayerCar car; }",
            similarity_score=0.95,
            retrieval_method="overview",
        ),
        RetrievedChunk(
            context_id=3,
            chunk_id="c3",
            file_path="src/engine/GameLoop.java",
            start_line=1,
            end_line=40,
            language="java",
            primary_symbol="GameLoop",
            symbol_type="class",
            source_content="public class GameLoop implements Runnable { public void run() {} }",
            similarity_score=0.9,
            retrieval_method="overview",
        ),
    ]

    service.retrieval_service.retrieve = MagicMock(return_value=chunks)

    # 1. Test Project Overview
    resp_overview = service.ask(project, "Explain this project")
    assert resp_overview.has_sufficient_evidence is True
    assert "### Project Overview: TestRacingGame" in resp_overview.answer
    assert "Architecture & Design Structure" in resp_overview.answer
    assert "[Source 1]" in resp_overview.answer
    assert "[Source 2]" in resp_overview.answer
    assert len(resp_overview.citations) >= 2

    # 2. Test Entry Point
    resp_entry = service.ask(project, "Where is the entry point?")
    assert "### Application Entry Point: TestRacingGame" in resp_entry.answer
    assert "src/main/Main.java" in resp_entry.answer
    assert "[Source 1]" in resp_entry.answer
    assert len(resp_entry.citations) >= 1


def test_word_boundary_intent_matching():
    """Verify word-boundary matching prevents substring collision (e.g. 'db' in 'feedback')."""
    qp = QueryProcessor(embedding_service=MagicMock(embed_query=lambda q: [0.1] * 384))

    # 'feedback' and 'feedback_engine.py' must be COMPONENT_SPECIFIC, not database
    q_fb = qp.process("feedback")
    assert q_fb.query_intent == "COMPONENT_SPECIFIC"
    assert "feedback" in q_fb.extracted_identifiers

    q_fbe = qp.process("feedback_engine.py")
    assert q_fbe.query_intent == "COMPONENT_SPECIFIC"
    assert "feedback_engine.py" in q_fbe.extracted_paths

    q_exp_fb = qp.process("Explain the purpose of feedback_engine.py.")
    assert q_exp_fb.query_intent == "COMPONENT_SPECIFIC"
    assert "feedback_engine.py" in q_exp_fb.extracted_paths

    # Database tokens
    q_db1 = qp.process("database")
    assert q_db1.query_intent == "COMPONENT_SPECIFIC"

    q_db2 = qp.process("db")
    assert q_db2.query_intent == "COMPONENT_SPECIFIC"

    q_db3 = qp.process("SQL database")
    assert q_db3.query_intent == "COMPONENT_SPECIFIC"

    q_db4 = qp.process("persistent storage")
    assert q_db4.query_intent == "COMPONENT_SPECIFIC"

    # Overview and Entry point
    q_ov = qp.process("project overview")
    assert q_ov.query_intent == "PROJECT_OVERVIEW"

    q_ep = qp.process("entry point")
    assert q_ep.query_intent == "ENTRY_POINT"


def test_fallback_database_and_negative_control():
    """Verify dynamic database detection and negative controls in fallback mode."""
    mock_db = MagicMock()
    mock_db.query.return_value.filter.return_value.first.return_value = None  # File does not exist

    mock_llm = MagicMock()
    mock_llm.generate_response.side_effect = Exception("API rate limit exceeded")

    service = RAGService(
        db=mock_db,
        llm_provider=mock_llm,
        query_processor=QueryProcessor(embedding_service=MagicMock(embed_query=lambda q: [0.1] * 384)),
        citation_service=CitationService(),
    )

    project_py = Project(id="proj-py", name="InterviewSystem", local_path="/tmp/fake")
    sqlite_chunk = RetrievedChunk(
        context_id=1,
        chunk_id="db1",
        file_path="interview_system/database.py",
        start_line=1,
        end_line=50,
        language="python",
        primary_symbol="init_db",
        symbol_type="function",
        source_content="import sqlite3\ndef init_db():\n    cursor.execute('CREATE TABLE IF NOT EXISTS students (id INT)')",
        similarity_score=0.9,
        retrieval_method="semantic",
    )
    service.retrieval_service.retrieve = MagicMock(return_value=[sqlite_chunk])

    # 1. Database explanation uses actual SQLite evidence
    resp_db = service.ask(project_py, "Explain the database and its role.")
    assert "SQLite" in resp_db.answer
    assert "students" in resp_db.answer
    assert "[Source 1]" in resp_db.answer

    # 2. Negative control: asking for absent component
    service.retrieval_service.retrieve = MagicMock(return_value=[sqlite_chunk])
    resp_absent = service.ask(project_py, "What is PlayerCar.java?")
    assert "could not find" in resp_absent.answer or "does not exist" in resp_absent.answer
    assert resp_absent.has_sufficient_evidence is False

    # 3. Substring regression: feedback_engine.py does not trigger database fallback
    resp_sub = service.ask(project_py, "Explain the purpose of feedback_engine.py.")
    assert "could not find" in resp_sub.answer or "does not exist" in resp_sub.answer
    assert "database" not in resp_sub.answer.lower()[:150]

