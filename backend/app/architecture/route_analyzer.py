import os
import re
from typing import List, Dict, Any, Tuple
from app.architecture.architecture_models import ComponentData, RelationshipData


class RouteAnalyzer:
    """Extracts REST API endpoints and router mappings for supported backend frameworks."""

    FASTAPI_ROUTE_PATTERN = re.compile(
        r"@(?:router|app)\.(get|post|put|delete|patch|options|head)\s*\(\s*['\"](.*?)['\"]",
        re.IGNORECASE,
    )
    EXPRESS_ROUTE_PATTERN = re.compile(
        r"(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*['\"](.*?)['\"]",
        re.IGNORECASE,
    )

    @classmethod
    def analyze_routes(
        cls,
        files: List[Any],
        root_path: str,
    ) -> Tuple[List[ComponentData], List[RelationshipData]]:
        route_components: List[ComponentData] = []
        relationships: List[RelationshipData] = []

        for f in files:
            file_path = getattr(f, "file_path", "")
            language = (getattr(f, "language", "") or "").lower()
            if not file_path:
                continue

            full_path = os.path.join(root_path, file_path)
            if not os.path.isfile(full_path):
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as file_obj:
                    for idx, line in enumerate(file_obj, start=1):
                        clean = line.strip()

                        # FastAPI (Python)
                        if language == "python":
                            m = cls.FASTAPI_ROUTE_PATTERN.search(clean)
                            if m:
                                method = m.group(1).upper()
                                path = m.group(2)
                                comp_key = f"endpoint:{method}:{path}"
                                route_components.append(
                                    ComponentData(
                                        component_key=comp_key,
                                        component_name=f"{method} {path}",
                                        component_type="endpoint",
                                        file_path=file_path,
                                        start_line=idx,
                                        end_line=idx,
                                        description=f"FastAPI `{method}` route handling `{path}`.",
                                        confidence=1.0,
                                        metadata={"method": method, "path": path, "framework": "FastAPI"},
                                    )
                                )

                        # Express (JS/TS)
                        elif language in ("javascript", "typescript", "jsx", "tsx"):
                            m = cls.EXPRESS_ROUTE_PATTERN.search(clean)
                            if m:
                                method = m.group(1).upper()
                                path = m.group(2)
                                comp_key = f"endpoint:{method}:{path}"
                                route_components.append(
                                    ComponentData(
                                        component_key=comp_key,
                                        component_name=f"{method} {path}",
                                        component_type="endpoint",
                                        file_path=file_path,
                                        start_line=idx,
                                        end_line=idx,
                                        description=f"Express `{method}` route handling `{path}`.",
                                        confidence=1.0,
                                        metadata={"method": method, "path": path, "framework": "Express"},
                                    )
                                )
            except Exception:
                pass

        return route_components, relationships
