import threading
from typing import Dict, Optional
import tree_sitter
from tree_sitter import Language, Parser
import tree_sitter_python
import tree_sitter_javascript
import tree_sitter_typescript
import tree_sitter_java
import tree_sitter_sql


class ParserFactory:
    """Thread-safe factory that initializes and caches Tree-sitter parsers."""
    _lock = threading.Lock()
    _languages: Dict[str, Language] = {}

    @classmethod
    def get_language(cls, language_name: str) -> Optional[Language]:
        lang_key = language_name.lower().strip()
        with cls._lock:
            if lang_key in cls._languages:
                return cls._languages[lang_key]

            lang_instance = None
            try:
                if lang_key == "python":
                    lang_instance = Language(tree_sitter_python.language())
                elif lang_key == "javascript":
                    lang_instance = Language(tree_sitter_javascript.language())
                elif lang_key == "typescript":
                    lang_instance = Language(tree_sitter_typescript.language_typescript())
                elif lang_key == "tsx":
                    lang_instance = Language(tree_sitter_typescript.language_tsx())
                elif lang_key == "java":
                    lang_instance = Language(tree_sitter_java.language())
                elif lang_key == "sql":
                    lang_instance = Language(tree_sitter_sql.language())
            except Exception as e:
                # Log parser initialization failure if grammar cannot be loaded
                return None

            if lang_instance:
                cls._languages[lang_key] = lang_instance
                return lang_instance
            return None

    @classmethod
    def create_parser(cls, language_name: str) -> Optional[Parser]:
        """Creates a fresh Tree-sitter Parser instance configured for the target language."""
        lang = cls.get_language(language_name)
        if not lang:
            return None
        parser = Parser()
        parser.language = lang
        return parser
