import pytest
from app.rag.query_processor import QueryProcessor


def test_query_processor_validation():
    processor = QueryProcessor()

    with pytest.raises(ValueError, match="empty"):
        processor.process("")

    with pytest.raises(ValueError, match="empty"):
        processor.process("   ")

    with pytest.raises(ValueError, match="at least 2 characters"):
        processor.process("a")

    with pytest.raises(ValueError, match="exceeds maximum"):
        processor.process("x" * 2005)


def test_query_processor_identifier_extraction():
    processor = QueryProcessor()
    query = (
        "How does `TokenAuthenticator` verify the user in authService.ts? "
        "Explain the submit_order flow and check OrderProcessor in db/schema.sql."
    )
    processed = processor.process(query)

    assert processed.clean_query == query
    assert len(processed.query_embedding) == 384  # all-MiniLM-L6-v2 dimension

    # Verify extracted identifiers
    assert "TokenAuthenticator" in processed.extracted_identifiers
    assert "submit_order" in processed.extracted_identifiers
    assert "OrderProcessor" in processed.extracted_identifiers

    # Verify extracted paths
    assert "authService.ts" in processed.extracted_paths
    assert "db/schema.sql" in processed.extracted_paths
