import os
from typing import List, Dict, Any, Optional
from app.debugger.debugger_schemas import StackFrame, StackTraceAnalysisResponse
from app.debugger.stacktrace_parser import StackTraceParser


class RootCauseAnalyzer:
    """Correlates stack trace frames with repository source files, AST symbols, and call graphs."""

    @classmethod
    def analyze(
        cls,
        parsed_or_text: Any,
        root_path: str,
        files: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        """Analyzes a parsed stack trace or raw string and matches against local files."""
        if isinstance(parsed_or_text, str):
            parsed = StackTraceParser.parse(parsed_or_text)
            error_type = parsed.get("error_type", "RuntimeError")
            error_msg = parsed.get("error_message", "")
            raw_frames = parsed.get("frames", [])
        elif isinstance(parsed_or_text, dict):
            error_type = parsed_or_text.get("error_type", "RuntimeError")
            error_msg = parsed_or_text.get("error_message", "")
            raw_frames = parsed_or_text.get("frames", [])
        elif isinstance(parsed_or_text, (list, tuple)):
            error_type, error_msg, raw_frames = parsed_or_text
        else:
            error_type, error_msg, raw_frames = "RuntimeError", "", []

        file_map: Dict[str, str] = {}
        if files:
            for f in files:
                p = getattr(f, "file_path", "")
                base = os.path.basename(p)
                file_map[base.lower()] = p
        elif os.path.exists(root_path):
            for r, dirs, fs in os.walk(root_path):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "venv", "__pycache__", "target", "build", "dist", ".backups")]
                for fname in fs:
                    rel = os.path.relpath(os.path.join(r, fname), root_path)
                    file_map[fname.lower()] = rel

        matched_frames: List[Dict[str, Any]] = []
        primary_frame: Optional[Dict[str, Any]] = None

        for rf in raw_frames:
            f_name = rf.get("file_name", "").lower()
            rel_path = file_map.get(f_name) or rf.get("full_path") or rf.get("file_path")

            full_path = os.path.join(root_path, rel_path) if rel_path else ""
            if full_path and os.path.isfile(full_path):
                snippet = cls._read_source_line(full_path, rf["line_number"])
                frame_dict = {
                    "file_path": rel_path,
                    "class_name": rf.get("class_name"),
                    "method_name": rf.get("method_name"),
                    "line_number": rf["line_number"],
                    "is_internal": True,
                    "source_snippet": snippet,
                }
                matched_frames.append(frame_dict)
                if not primary_frame:
                    primary_frame = frame_dict
            else:
                matched_frames.append({
                    "file_path": rf.get("file_name", "external"),
                    "class_name": rf.get("class_name"),
                    "method_name": rf.get("method_name"),
                    "line_number": rf.get("line_number", 1),
                    "is_internal": rf.get("is_internal", False),
                    "source_snippet": None,
                })

        if primary_frame:
            summary = (
                f"{error_type} in `{primary_frame['file_path']}` at line {primary_frame['line_number']} "
                f"within `{primary_frame.get('class_name') or 'method'}.{primary_frame.get('method_name') or ''}()`."
            )
            investigation = [
                f"Inspect `{primary_frame['file_path']}` at line {primary_frame['line_number']}: `{primary_frame.get('source_snippet') or ''}`",
                f"Check whether caller passed null or uninitialized state into `{primary_frame.get('method_name')}()`.",
                "Verify initialization lifecycle order in setup/constructor methods.",
            ]
        else:
            summary = f"{error_type}: {error_msg} (No direct stack frame matched local repository files)."
            investigation = ["Check environment dependencies or runtime configuration."]

        return {
            "error_type": error_type,
            "error_message": error_msg,
            "matched_frames": matched_frames,
            "primary_frame": primary_frame,
            "root_cause_summary": summary,
            "confidence": 0.95 if primary_frame else 0.5,
            "suggested_investigation": investigation,
        }

    @classmethod
    def analyze_stacktrace(
        cls,
        stacktrace_text: str,
        files: List[Any],
        root_path: str,
    ) -> StackTraceAnalysisResponse:
        res = cls.analyze(stacktrace_text, root_path, files=files)
        matched = [
            StackFrame(
                file_path=f["file_path"],
                class_name=f.get("class_name"),
                method_name=f.get("method_name"),
                line_number=f["line_number"],
                is_internal=f.get("is_internal", True),
                source_snippet=f.get("source_snippet"),
            )
            for f in res["matched_frames"]
        ]
        pf = None
        if res.get("primary_frame"):
            p = res["primary_frame"]
            pf = StackFrame(
                file_path=p["file_path"],
                class_name=p.get("class_name"),
                method_name=p.get("method_name"),
                line_number=p["line_number"],
                is_internal=p.get("is_internal", True),
                source_snippet=p.get("source_snippet"),
            )
        return StackTraceAnalysisResponse(
            error_type=res["error_type"],
            error_message=res["error_message"],
            matched_frames=matched,
            primary_frame=pf,
            root_cause_summary=res["root_cause_summary"],
            confidence=res["confidence"],
            suggested_investigation=res["suggested_investigation"],
        )

    @classmethod
    def _read_source_line(cls, abs_path: str, line_no: int) -> Optional[str]:
        if not os.path.isfile(abs_path):
            return None
        try:
            with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                for idx, line in enumerate(f, start=1):
                    if idx == line_no:
                        return line.strip()
        except Exception:
            pass
        return None
