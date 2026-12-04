import os
import pytest
from app.rag.source_verifier import SourceVerifier, SourceVerificationError


def test_source_verifier_line_extraction(tmp_path):
    # Setup sample source file
    code = (
        "def hello_world():\n"
        "    print('Line 2')\n"
        "    print('Line 3')\n"
        "    return True\n"
    )
    test_file = tmp_path / "hello.py"
    test_file.write_text(code, encoding="utf-8")

    verifier = SourceVerifier(str(tmp_path))

    # Valid slice
    snippet, start, end = verifier.verify_and_extract_slice("hello.py", 2, 3)
    assert start == 2
    assert end == 3
    assert "Line 2" in snippet
    assert "Line 3" in snippet
    assert "hello_world" not in snippet

    # Clamping test
    snippet, start, end = verifier.verify_and_extract_slice("hello.py", 1, 100)
    assert start == 1
    assert end == 4
    assert "def hello_world" in snippet
    assert "return True" in snippet


def test_source_verifier_traversal_rejection(tmp_path):
    verifier = SourceVerifier(str(tmp_path))

    # Path traversal attempts
    with pytest.raises(SourceVerificationError):
        verifier.verify_and_extract_slice("../outside.py", 1, 5)

    with pytest.raises(SourceVerificationError):
        verifier.verify_and_extract_slice("/etc/passwd", 1, 5)

    with pytest.raises(SourceVerificationError):
        verifier.verify_and_extract_slice("non_existent_file.py", 1, 5)
