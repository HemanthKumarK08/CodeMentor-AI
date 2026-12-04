import os
from typing import Dict, Any, List, Optional
from app.debugger.debugger_schemas import CitationRef


class DebugContextRetriever:
    """Retrieves concise, targeted code context and enclosing symbol metadata for bug investigation."""

    @classmethod
    def get_context_for_range(
        cls,
        root_path: str,
        file_path: str,
        start_line: int,
        end_line: int,
        context_radius: int = 12,
    ) -> Dict[str, Any]:
        abs_path = os.path.join(root_path, file_path)
        if not os.path.isfile(abs_path):
            return {
                "file_path": file_path,
                "lines_range": f"{start_line}-{end_line}",
                "snippet": "Source file not found on disk.",
                "original_range_content": "",
                "citations": [],
            }

        try:
            with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                all_lines = f.readlines()
        except Exception:
            all_lines = []

        total = len(all_lines)
        c_start = max(1, start_line - context_radius)
        c_end = min(total, end_line + context_radius)

        context_lines = []
        for idx in range(c_start, c_end + 1):
            prefix = ">> " if start_line <= idx <= end_line else "   "
            line_str = all_lines[idx - 1].rstrip("\r\n")
            context_lines.append(f"{prefix}{idx:4d} | {line_str}")

        orig_range = "".join(all_lines[max(0, start_line - 1) : end_line])

        return {
            "file_path": file_path,
            "start_line": start_line,
            "end_line": end_line,
            "context_start_line": c_start,
            "context_end_line": c_end,
            "snippet": "\n".join(context_lines),
            "original_range_content": orig_range,
            "citations": [
                CitationRef(
                    file_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                )
            ],
        }


ContextRetriever = DebugContextRetriever

