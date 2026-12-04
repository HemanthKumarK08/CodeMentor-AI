import re
from typing import List, Dict, Any, Optional, Tuple


class ParsedStackTrace(dict):
    """A dictionary that can also be unpacked as a 3-tuple (error_type, error_message, frames)."""

    def __iter__(self):
        yield self.get("error_type", "RuntimeError")
        yield self.get("error_message", "")
        yield self.get("frames", [])


class StackTraceParser:
    """Parses multiline runtime error stack traces across Java, Python, and JavaScript/TypeScript."""

    # Java: at package.Class.method(File.java:123)
    JAVA_FRAME_REGEX = re.compile(
        r"^\s*at\s+([\w\.$]+)\.([\w\$<>-]+)\((?:([A-Za-z0-9_]+\.java):(\d+)|Unknown Source|Native Method)\)"
    )

    # Python: File "path/to/file.py", line 123, in method_name
    PYTHON_FRAME_REGEX = re.compile(
        r'^\s*File\s+["\']([^"\']+)["\'],\s+line\s+(\d+)(?:,\s+in\s+([A-Za-z0-9_<>]+))?'
    )

    # JS / Node: at Class.method (path/to/file.js:123:45) or at path/to/file.js:123:45
    JS_FRAME_REGEX = re.compile(
        r"^\s*at\s+(?:([A-Za-z0-9_\.$<>]+)\s+\()?([^:()]+):(\d+)(?::\d+)?\)?$"
    )

    @classmethod
    def parse(cls, stacktrace_text: str) -> ParsedStackTrace:
        if not stacktrace_text or not stacktrace_text.strip():
            return ParsedStackTrace(
                language="unknown",
                error_type="UnknownError",
                error_message="No stack trace provided.",
                frames=[],
            )

        lines = stacktrace_text.strip().splitlines()
        detected_language = "unknown"
        error_type = "RuntimeError"
        error_message = ""
        frames: List[Dict[str, Any]] = []

        # 1. Detect Java Exception Header: e.g. Exception in thread "..." java.lang.NullPointerException: message
        first_line = lines[0].strip()
        m_java_header = re.search(r"(?:Exception in thread \"[^\"]+\"\s+)?([A-Za-z0-9_\.]+(?:Exception|Error)):?\s*(.*)$", first_line)
        if m_java_header:
            detected_language = "java"
            error_type = m_java_header.group(1)
            error_message = m_java_header.group(2).strip() or "Runtime Java Exception"

        # 2. Detect Python Traceback Header & Tail
        elif "Traceback (most recent call last):" in stacktrace_text:
            detected_language = "python"
            last_line = lines[-1].strip()
            m_py = re.match(r"^([A-Za-z0-9_]+Error|[A-Za-z0-9_]+Exception):\s*(.*)$", last_line)
            if m_py:
                error_type = m_py.group(1)
                error_message = m_py.group(2).strip()
            else:
                error_type = "PythonException"
                error_message = last_line

        # 3. Detect JavaScript / Node.js Error Header
        elif ":" in first_line and any(k in first_line for k in ("Error", "TypeError", "ReferenceError", "SyntaxError")):
            detected_language = "javascript"
            parts = first_line.split(":", 1)
            error_type = parts[0].strip()
            error_message = parts[1].strip() if len(parts) > 1 else ""

        # Extract frames
        for line in lines:
            # Check Java frame
            m_java = cls.JAVA_FRAME_REGEX.match(line)
            if m_java:
                if detected_language == "unknown":
                    detected_language = "java"
                class_full = m_java.group(1)
                method_name = m_java.group(2)
                file_name = m_java.group(3) or f"{class_full.split('.')[-1]}.java"
                line_no = int(m_java.group(4)) if m_java.group(4) else 1
                is_internal = not any(pkg in class_full for pkg in ("javax.", "java.", "sun.", "com.sun."))
                frames.append({
                    "file_name": file_name,
                    "file_path": file_name,
                    "class_name": class_full.split(".")[-1],
                    "full_class_name": class_full,
                    "method_name": method_name,
                    "line_number": line_no,
                    "language": "java",
                    "is_internal": is_internal,
                })
                continue

            # Check Python frame
            m_py = cls.PYTHON_FRAME_REGEX.match(line)
            if m_py:
                if detected_language == "unknown":
                    detected_language = "python"
                raw_path = m_py.group(1)
                line_no = int(m_py.group(2))
                func_name = m_py.group(3) or "<module>"
                frames.append({
                    "file_name": raw_path.replace("\\", "/").split("/")[-1],
                    "file_path": raw_path,
                    "full_path": raw_path,
                    "method_name": func_name,
                    "line_number": line_no,
                    "language": "python",
                    "is_internal": True,
                })
                continue

            # Check JS/TS frame
            m_js = cls.JS_FRAME_REGEX.match(line)
            if m_js:
                if detected_language == "unknown":
                    detected_language = "javascript"
                func_name = m_js.group(1) or "<anonymous>"
                raw_path = m_js.group(2)
                line_no = int(m_js.group(3))
                frames.append({
                    "file_name": raw_path.replace("\\", "/").split("/")[-1],
                    "file_path": raw_path,
                    "full_path": raw_path,
                    "method_name": func_name,
                    "line_number": line_no,
                    "language": "javascript",
                    "is_internal": True,
                })
                continue

        return ParsedStackTrace(
            language=detected_language,
            error_type=error_type,
            error_message=error_message,
            frames=frames,
        )
