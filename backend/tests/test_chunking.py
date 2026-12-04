import pytest
from app.parsing.tree_sitter_parser import TreeSitterParser
from app.indexing.chunking_service import ChunkingService


def test_chunking_small_symbols():
    code = """def func_one():
    return 1

def func_two():
    return 2
"""
    parse_res = TreeSitterParser.parse_source_code(code, "test.py", "python")
    chunker = ChunkingService(target_chunk_lines=50, max_chunk_lines=100)
    chunks = chunker.chunk_file("p1", "test.py", code, parse_res)

    assert len(chunks) == 2
    assert chunks[0].symbol_name == "func_one"
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 2
    assert chunks[0].chunking_strategy == "ast_symbol"

    assert chunks[1].symbol_name == "func_two"
    assert chunks[1].start_line == 4
    assert chunks[1].end_line == 5


def test_chunking_oversized_symbol_splitting():
    # Generate function with 300 lines
    body_lines = [f"    x_{i} = {i}" for i in range(250)]
    code = "def huge_monolithic_function():\n" + "\n".join(body_lines) + "\n    return True\n"

    parse_res = TreeSitterParser.parse_source_code(code, "big.py", "python")
    chunker = ChunkingService(target_chunk_lines=80, max_chunk_lines=100, overlap_lines=15)
    chunks = chunker.chunk_file("p1", "big.py", code, parse_res)

    # Must be split into multiple overlapping chunks
    assert len(chunks) >= 3
    for c in chunks:
        assert c.chunking_strategy == "ast_split"
        assert c.symbol_name == "huge_monolithic_function"
        assert c.end_line >= c.start_line


def test_deterministic_chunk_ids_and_hashes():
    code = "def sample():\n    return 'hello'\n"
    parse_res = TreeSitterParser.parse_source_code(code, "sample.py", "python")
    chunker = ChunkingService()

    chunks_1 = chunker.chunk_file("proj-1", "sample.py", code, parse_res)
    chunks_2 = chunker.chunk_file("proj-1", "sample.py", code, parse_res)

    # Identical content in same project must yield exact identical chunk_id
    assert chunks_1[0].chunk_id == chunks_2[0].chunk_id
    assert chunks_1[0].chunk_hash == chunks_2[0].chunk_hash

    # Modified content produces different hash
    code_mod = "def sample():\n    return 'world'\n"
    parse_mod = TreeSitterParser.parse_source_code(code_mod, "sample.py", "python")
    chunks_mod = chunker.chunk_file("proj-1", "sample.py", code_mod, parse_mod)
    assert chunks_1[0].chunk_hash != chunks_mod[0].chunk_hash


def test_fallback_line_chunking_without_ast():
    # Unsupported or unparsed file content
    plain_text = "\n".join([f"Config key_{i} = value_{i}" for i in range(120)])
    chunker = ChunkingService(target_chunk_lines=50, max_chunk_lines=60, overlap_lines=10)
    chunks = chunker.chunk_file("proj-1", "app.conf", plain_text, parse_result=None)

    assert len(chunks) >= 2
    for c in chunks:
        assert c.chunking_strategy == "line_fallback"
        assert c.symbol_name is None
