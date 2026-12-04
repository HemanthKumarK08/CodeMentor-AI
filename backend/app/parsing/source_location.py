from dataclasses import dataclass


@dataclass(frozen=True)
class SourceLocation:
    """1-based source location coordinates for accurate code citations."""
    start_line: int  # 1-based, inclusive
    end_line: int    # 1-based, inclusive
    start_column: int = 1
    end_column: int = 1

    def to_dict(self) -> dict:
        return {
            "start_line": self.start_line,
            "end_line": self.end_line,
            "start_column": self.start_column,
            "end_column": self.end_column,
        }
