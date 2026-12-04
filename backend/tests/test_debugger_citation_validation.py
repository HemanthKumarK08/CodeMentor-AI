import os
import pytest
from app.debugger.citation_validator import CitationValidator
from app.debugger.debugger_schemas import CitationRef


def test_citation_validation_valid_file_and_range(tmp_path):
    src_file = tmp_path / "Main.java"
    src_file.write_text(
        "public class Main {\n"
        "    public static void main(String[] args) {\n"
        "        System.out.println(\"Hello\");\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )

    citation = CitationRef(
        file_path="Main.java",
        start_line=2,
        end_line=4,
        symbol_name="main",
    )

    is_valid, validated, reason = CitationValidator.validate_citation(str(tmp_path), citation)
    assert is_valid is True
    assert validated is not None
    assert validated.file_path == "Main.java"
    assert validated.start_line == 2
    assert validated.end_line == 4
    assert validated.symbol_name == "main"


def test_citation_validation_rejects_nonexistent_file(tmp_path):
    citation = CitationRef(file_path="NonExistent.java", start_line=1, end_line=5)
    is_valid, validated, reason = CitationValidator.validate_citation(str(tmp_path), citation)
    assert is_valid is False
    assert validated is None
    assert "does not exist in repository vault" in reason


def test_citation_validation_rejects_path_traversal(tmp_path):
    citation = CitationRef(file_path="../../etc/passwd", start_line=1, end_line=5)
    is_valid, validated, reason = CitationValidator.validate_citation(str(tmp_path), citation)
    assert is_valid is False
    assert "escapes project directory" in reason


def test_citation_validation_rejects_symlink(tmp_path):
    real_file = tmp_path / "Real.java"
    real_file.write_text("class Real {}", encoding="utf-8")
    link_file = tmp_path / "Link.java"
    os.symlink(str(real_file), str(link_file))

    citation = CitationRef(file_path="Link.java", start_line=1, end_line=1)
    is_valid, validated, reason = CitationValidator.validate_citation(str(tmp_path), citation)
    assert is_valid is False
    assert "referenced path is a symbolic link" in reason


def test_citation_validation_rejects_protected_files(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("DB_PASSWORD=secret", encoding="utf-8")

    citation = CitationRef(file_path=".env", start_line=1, end_line=1)
    is_valid, validated, reason = CitationValidator.validate_citation(str(tmp_path), citation)
    assert is_valid is False
    assert "protected file" in reason


def test_citation_validation_rejects_exceeded_line_count(tmp_path):
    src_file = tmp_path / "Short.java"
    src_file.write_text("class Short {}\n", encoding="utf-8")  # 1 line

    citation = CitationRef(file_path="Short.java", start_line=50, end_line=60)
    is_valid, validated, reason = CitationValidator.validate_citation(str(tmp_path), citation)
    assert is_valid is False
    assert "exceeds file line count" in reason


def test_citation_validation_clamps_end_line(tmp_path):
    src_file = tmp_path / "Bounded.java"
    src_file.write_text("line 1\nline 2\nline 3\n", encoding="utf-8")  # 3 lines

    citation = CitationRef(file_path="Bounded.java", start_line=2, end_line=10)
    is_valid, validated, reason = CitationValidator.validate_citation(str(tmp_path), citation)
    assert is_valid is True
    assert validated.end_line == 3  # clamped to total_lines


def test_validate_citations_batch_filters_invalid(tmp_path):
    valid_file = tmp_path / "A.java"
    valid_file.write_text("class A {}\n", encoding="utf-8")

    raw_list = [
        CitationRef(file_path="A.java", start_line=1, end_line=1),
        CitationRef(file_path="NonExistent.java", start_line=1, end_line=1),
        CitationRef(file_path="../escape.txt", start_line=1, end_line=1),
    ]

    filtered = CitationValidator.validate_citations(str(tmp_path), raw_list)
    assert len(filtered) == 1
    assert filtered[0].file_path == "A.java"
