import hashlib
from dataclasses import dataclass, field
from typing import List, Optional
from app.parsing.source_location import SourceLocation


@dataclass
class ExtractedSymbol:
    """Represents a structured code construct extracted via AST parsing."""
    name: str
    symbol_type: str  # function, async_function, class, method, interface, type_alias, enum, sql_table, sql_statement
    language: str
    file_path: str
    start_line: int  # 1-based, inclusive
    end_line: int    # 1-based, inclusive
    source_text: str
    parent_symbol: Optional[str] = None
    imports: List[str] = field(default_factory=list)
    docstring: Optional[str] = None
    parse_status: str = "PARSED"
    symbol_hash: str = ""

    def __post_init__(self):
        if not self.symbol_hash:
            # Deterministic SHA-256 hash of normalized symbol content
            norm_content = self.source_text.strip().encode("utf-8")
            self.symbol_hash = hashlib.sha256(norm_content).hexdigest()

    @property
    def location(self) -> SourceLocation:
        return SourceLocation(start_line=self.start_line, end_line=self.end_line)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "symbol_type": self.symbol_type,
            "language": self.language,
            "file_path": self.file_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "parent_symbol": self.parent_symbol,
            "symbol_hash": self.symbol_hash,
            "imports": self.imports,
            "parse_status": self.parse_status,
        }


@dataclass
class FileParseResult:
    """Comprehensive AST parse output for a single repository source file."""
    file_path: str
    language: str
    total_lines: int
    symbols: List[ExtractedSymbol] = field(default_factory=list)
    parse_status: str = "PARSED"  # PARSED, PARTIAL_ERROR, FAILED, UNSUPPORTED
    error_message: Optional[str] = None
    has_syntax_errors: bool = False

    def to_dict(self) -> dict:
        return {
            "file_path": self.file_path,
            "language": self.language,
            "total_lines": self.total_lines,
            "symbols_count": len(self.symbols),
            "parse_status": self.parse_status,
            "has_syntax_errors": self.has_syntax_errors,
            "error_message": self.error_message,
        }
