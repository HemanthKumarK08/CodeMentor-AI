import re
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from app.indexing.embedding_service import EmbeddingService

logger = logging.getLogger("codementor.rag.query_processor")


@dataclass
class ProcessedQuery:
    """Preprocessed user query containing technical tokens, query intent, and vector embedding."""
    raw_query: str
    clean_query: str
    query_intent: str = "GENERAL"  # "PROJECT_OVERVIEW", "ENTRY_POINT", "COMPONENT_SPECIFIC", "GENERAL"
    extracted_identifiers: List[str] = field(default_factory=list)
    extracted_paths: List[str] = field(default_factory=list)
    extracted_languages: List[str] = field(default_factory=list)
    query_embedding: List[float] = field(default_factory=list)


class QueryProcessor:
    """Validates user questions, extracts programming identifiers, classifies intent, and computes vector embeddings."""

    # Intent regex patterns
    PROJECT_OVERVIEW_PATTERNS = [
        r"\b(?:explain|describe|tell me about|what is|what does)\s+(?:this|the)?\s*(?:project|app|application|codebase|repository|system|program)\b",
        r"\b(?:explain|describe|what are|list)\s+(?:the\s+)?features\s+(?:of\s+)?(?:this|the)?\s*(?:project|app|codebase|repository|program)?\b",
        r"\bfeatures?\s+of\s+(?:this|the)?\s*(?:project|app|application|codebase)\b",
        r"\b(?:project|codebase|system|architecture|software)\s+(?:overview|summary|structure|tech\s*stack|stack)\b",
        r"\b(?:what\s+does\s+this\s+(?:app|application|project|codebase)\s+do)\b",
        r"\b(?:how\s+does\s+(?:this|the)\s+(?:app|application|project|codebase)\s+work)\b",
        r"\b(?:how\s+(?:this|the)\s+(?:app|application|project|codebase)\s+works?)\b",
        r"\b(?:explain\s+how\s+(?:the|this)?\s*(?:project|app|codebase)\s+works?)\b",
        r"\b(?:what\s+is\s+(?:the\s+)?(?:main\s+)?purpose\s+of\s+(?:this|the)\s+(?:app|application|project|codebase))\b",
        r"\b(?:which|what)\s+(?:programming\s+)?(?:language|frameworks?|tech\s*stack|libraries)\b",
        r"\b(?:give\s+me\s+an?\s+(?:overview|summary|walkthrough))\b",
        r"^(?:explain\s+project|overview|summary|project\s+summary|architecture)$",
    ]

    ENTRY_POINT_PATTERNS = [
        r"\b(?:entry\s*point|where does (?:it|the app|the application|the program|execution) start)\b",
        r"\b(?:how does (?:it|the app|the application) start|startup|bootstrap|entrypoint)\b",
        r"\b(?:main\s*(?:method|function|class)|where is main)\b",
        r"\b(?:starting\s*point|initialization\s*flow)\b",
        r"\b(?:execution\s+flow|startup\s+flow|application\s+startup(?:\s+flow)?)\b",
    ]

    COMPONENT_SPECIFIC_PATTERNS = [
        r"\b(?:components?|modules?|classes?|services?)\b",
        r"\b(?:business\s+logic|core\s+logic|core\s+business)\b",
        r"\b(?:database|db|storage|schema|tables?|persistent|persistence)\b",
        r"\b(?:communicate|communication|interact|interaction)\b",
        r"\b(?:functions?|methods?|controllers?|handlers?|models?|views?|routers?|endpoints?)\b",
        r"\b(?:algorithm|computation|calculation|processing|workflow|pipeline)\b",
    ]

    def __init__(self, embedding_service: Optional[EmbeddingService] = None):
        self.embedding_service = embedding_service or EmbeddingService.get_instance()

    def process(self, query: str) -> ProcessedQuery:
        """Processes, classifies intent, and embeds a user query string."""
        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")

        clean = query.strip()
        if len(clean) < 2:
            raise ValueError("Query must be at least 2 characters long.")
        if len(clean) > 2000:
            raise ValueError("Query exceeds maximum allowed length of 2000 characters.")

        # Extract backticked or quoted identifiers e.g. `login`, 'User'
        quoted = re.findall(r"[`'\"]([A-Za-z0-9_.\-\/]+)[`'\"]", clean)

        # Extract snake_case identifiers e.g. create_access_token, user_id
        snake = re.findall(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b", clean)

        # Extract PascalCase / CamelCase identifiers e.g. AuthService, TokenAuthenticator
        camel = re.findall(r"\b[A-Z][a-zA-Z0-9]{2,}\b", clean)

        # Extract potential file paths e.g. auth.py, db/schema.sql
        paths = re.findall(r"\b[A-Za-z0-9_\-\/]+\.(?:py|js|jsx|ts|tsx|java|sql|json|md|html|css)\b", clean)

        # If single-token query that is not a generic stopword, treat as component identifier
        tokens = clean.split()
        single_word = tokens[0] if len(tokens) == 1 and re.match(r"^[A-Za-z0-9_\-]+$", tokens[0]) else None
        generic_stopwords = {"and", "the", "for", "with", "how", "what", "why", "who", "all", "app", "any", "help", "info", "overview", "project", "summary"}
        extra_idents = [single_word] if single_word and single_word.lower() not in generic_stopwords else []

        # Combine and deduplicate technical identifiers
        identifiers = list(dict.fromkeys(quoted + snake + camel + extra_idents))

        # Detect programming languages mentioned
        known_langs = ["java", "python", "typescript", "javascript", "sql", "html", "css"]
        extracted_langs = [l for l in known_langs if re.search(rf"\b{l}\b", clean, re.IGNORECASE)]

        # Intent classification
        intent = self._classify_intent(clean, identifiers, paths)

        # Generate query vector using existing model (all-MiniLM-L6-v2)
        query_vector = self.embedding_service.embed_query(clean)

        return ProcessedQuery(
            raw_query=query,
            clean_query=clean,
            query_intent=intent,
            extracted_identifiers=identifiers,
            extracted_paths=paths,
            extracted_languages=extracted_langs,
            query_embedding=query_vector,
        )

    def _classify_intent(self, text: str, identifiers: List[str], paths: List[str]) -> str:
        text_lower = text.lower()

        # Check for Entry Point intent
        for p in self.ENTRY_POINT_PATTERNS:
            if re.search(p, text_lower):
                return "ENTRY_POINT"

        # Check for Project Overview intent
        for p in self.PROJECT_OVERVIEW_PATTERNS:
            if re.search(p, text_lower):
                return "PROJECT_OVERVIEW"

        # If identifiers or paths are specified, it's component-specific
        if identifiers or paths:
            return "COMPONENT_SPECIFIC"

        # Check for Component-Specific keywords
        for p in self.COMPONENT_SPECIFIC_PATTERNS:
            if re.search(p, text_lower):
                return "COMPONENT_SPECIFIC"

        return "GENERAL"
