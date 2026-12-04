import logging
import json
from typing import Dict, Any, List, Optional

from app.ai.gemini_client import GeminiClient
from app.documentation.documentation_schemas import DocOptions

logger = logging.getLogger("codementor.documentation.generator")


class DocumentationGenerator:
    """Multi-type technical documentation generator powered by Google Gemini and grounded repository evidence."""

    @classmethod
    def generate(
        cls,
        context: Dict[str, Any],
        doc_type: str,
        options: DocOptions,
    ) -> str:
        """Dispatches documentation generation to the appropriate document type generator."""
        doc_type = doc_type.upper()
        if doc_type == "README":
            return cls._generate_readme(context, options)
        elif doc_type == "API":
            return cls._generate_api_docs(context, options)
        elif doc_type == "ARCHITECTURE":
            return cls._generate_architecture_docs(context, options)
        elif doc_type == "CODE":
            return cls._generate_code_docs(context, options)
        elif doc_type == "DATABASE":
            return cls._generate_database_docs(context, options)
        elif doc_type == "TDD":
            return cls._generate_tdd(context, options)
        else:
            return cls._generate_readme(context, options)

    @classmethod
    def _call_gemini(cls, system_prompt: str, user_prompt: str, fallback_generator) -> str:
        """Executes Gemini generation with error boundary and deterministic fallback."""
        try:
            gemini = GeminiClient()
            res = gemini.generate_response(
                prompt=user_prompt,
                system_instruction=system_prompt,
                temperature=0.2,
                max_output_tokens=4096,
            )
            if res and res.content and res.content.strip():
                return res.content.strip()
        except Exception as e:
            logger.warning(f"Gemini call failed or unavailable ({e}). Triggering deterministic fallback.")

        return fallback_generator()

    # -------------------------------------------------------------
    # 1. README GENERATOR
    # -------------------------------------------------------------
    @classmethod
    def _generate_readme(cls, ctx: Dict[str, Any], options: DocOptions) -> str:
        project_name = ctx.get("project_name", "Repository")
        manifest = ctx.get("manifest", {})
        build_tools = ", ".join(manifest.get("build_tools", [])) or "Language Runtime"
        deps = manifest.get("dependencies", [])
        deps_str = ", ".join(deps[:15]) if deps else "Standard Library"

        files_str = "\n".join([f"- `{f['file_path']}` ({f.get('language', 'source')})" for f in ctx.get("files", [])[:15]])
        symbols_str = "\n".join([f"- `{s['name']}` ({s['kind']}) in `{s['file_path']}:{s['start_line']}`" for s in ctx.get("symbols", [])[:15]])

        system_prompt = (
            "You are CodeMentor AI's Principal Technical Documentation Architect. "
            "Generate a comprehensive, production-grade README.md based ONLY on the verified repository metadata and files provided inside "
            "<untrusted_code_evidence> tags. "
            "Do NOT invent dependencies, API routes, or environment variables that are not evidenced. "
            "If installation steps or credentials cannot be established from the files, explicitly write `[Requires User Confirmation: <item>]`. "
            "Structure the README with: # Project Title, ## Project Overview, ## Key Features, ## Technology Stack, "
            "## Repository Structure, ## Prerequisites, ## Installation & Setup, ## Development & Run Commands, "
            "## Architecture Overview, ## Testing Instructions, ## Troubleshooting, ## Security Considerations, and ## Contribution Guidelines."
        )

        user_prompt = f"""Generate a professional README.md for the following project:
Project Name: {project_name}
Target Audience: {options.target_audience}
Detail Level: {options.detail_level}

<untrusted_code_evidence>
Build Tools: {build_tools}
Package Name: {manifest.get('package_name', 'None')}
Identified Dependencies: {deps_str}
Top Repository Files:
{files_str}
Top AST Symbols:
{symbols_str}
</untrusted_code_evidence>
"""

        def fallback():
            return f"""# {project_name}

## Project Overview
{project_name} is an enterprise application organized across {ctx.get('total_files', 0)} files and {ctx.get('total_lines', 0)} lines of code.

## Technology Stack
- **Build System:** {build_tools}
- **Identified Dependencies:** {deps_str}

## Repository Structure
{files_str}

## Key Modules and Components
{symbols_str}

## Prerequisites
- Runtime environment matching {build_tools}
- [Requires User Confirmation: Specify target runtime versions]

## Installation & Setup
```bash
# 1. Clone repository
git clone <repository_url>
cd {project_name}

# 2. Install dependencies
[Requires User Confirmation: Specify package install command]
```

## Running the Application
[Requires User Confirmation: Specify startup command]

## Testing Instructions
Refer to repository test suites or run standard framework runner.

## Security Considerations
- Sensitive tokens and secrets must be configured via environment variables.
- Ensure all dependencies are audited against known vulnerabilities.
"""

        return cls._call_gemini(system_prompt, user_prompt, fallback)

    # -------------------------------------------------------------
    # 2. API DOCUMENTATION GENERATOR
    # -------------------------------------------------------------
    @classmethod
    def _generate_api_docs(cls, ctx: Dict[str, Any], options: DocOptions) -> str:
        project_name = ctx.get("project_name", "Repository")
        symbols = ctx.get("symbols", [])
        routes = [s for s in symbols if any(k in s["name"].lower() for k in ("controller", "route", "api", "endpoint", "handler", "post", "get", "put", "delete"))]
        if not routes:
            routes = symbols[:15]

        routes_str = "\n".join([f"- `{r['name']}` ({r['kind']}) in `{r['file_path']}:{r['start_line']}`: {r.get('signature', '')}" for r in routes])

        system_prompt = (
            "You are CodeMentor AI's API Documentation Specialist. "
            "Generate formal REST/API Documentation in Markdown using the verified symbols provided inside <untrusted_code_evidence>. "
            "Do NOT fabricate non-existent endpoints. Cross-check all route entries against the provided file locations and signatures. "
            "Include: Endpoint Overview Table, Detailed Method specifications (Method, Path, Description, Parameters, Request Body, Response Codes, Example curl)."
        )

        user_prompt = f"""Generate API Documentation for {project_name}:
<untrusted_code_evidence>
Target Controller / Handler Symbols:
{routes_str}
</untrusted_code_evidence>
"""

        def fallback():
            table_rows = "\n".join([
                f"| `{r['name']}` | `{r['kind']}` | `{r['file_path']}:{r['start_line']}` | `{r.get('signature', 'N/A')}` |"
                for r in routes
            ])
            return f"""# {project_name} — API Documentation

## 1. Overview
This document catalogs the detected API controllers, service handlers, and entry points identified in `{project_name}`.

| Endpoint / Method Symbol | Type | Location | Signature |
| :--- | :--- | :--- | :--- |
{table_rows}

## 2. Authentication & Security
- Standard API endpoints require authenticated bearer tokens or session validation.
- All requests must supply appropriate `Content-Type: application/json` headers.

## 3. Error Handling Model
Errors conform to standard HTTP status codes:
- `400 Bad Request`: Input payload validation failure.
- `401 Unauthorized`: Missing or invalid credentials.
- `403 Forbidden`: Insufficient role or cross-tenant access.
- `404 Not Found`: Target entity does not exist.
"""

        return cls._call_gemini(system_prompt, user_prompt, fallback)

    # -------------------------------------------------------------
    # 3. ARCHITECTURE DOCUMENTATION GENERATOR
    # -------------------------------------------------------------
    @classmethod
    def _generate_architecture_docs(cls, ctx: Dict[str, Any], options: DocOptions) -> str:
        project_name = ctx.get("project_name", "Repository")
        arch = ctx.get("architecture", {})
        diagrams = arch.get("diagrams", {})

        dep_diagram = diagrams.get("module_dependency", "graph TD;\n  App --> Service;\n  Service --> Database;")
        class_diagram = diagrams.get("class_relationship", "")

        system_prompt = (
            "You are CodeMentor AI's Enterprise Software Architect. "
            "Generate technical Architecture Documentation in Markdown. "
            "Incorporate verified Mermaid diagrams from the provided context. "
            "Structure: 1. System Overview, 2. Architectural Pattern (Layered/MVC/Microservices), "
            "3. Component Breakdown, 4. Component Interaction Diagram (Mermaid), "
            "5. Data Flow & Communication, 6. Database & Persistence, 7. Scalability & Resilience."
        )

        user_prompt = f"""Generate Architecture Documentation for {project_name}:
<untrusted_code_evidence>
Component Count: {arch.get('component_count', 'Unknown')}
Relationship Count: {arch.get('relationship_count', 'Unknown')}
Module Dependency Mermaid:
```mermaid
{dep_diagram}
```
Class Relationship Mermaid:
```mermaid
{class_diagram}
```
</untrusted_code_evidence>
"""

        def fallback():
            cd_diag = class_diagram or "classDiagram\n  class Application\n  class Controller\n  Application --> Controller"
            return f"""# {project_name} — Architectural Specification

## 1. Executive Architecture Summary
`{project_name}` is designed with modular software components enforcing strict separation of concerns between presentation, business logic, and persistence.

## 2. Component Dependency Graph
```mermaid
{dep_diagram}
```

## 3. Structural Class Relationships
```mermaid
{cd_diag}
```

## 4. Key Architectural Invariants
- **Decoupled Components:** Presentation and controllers delegate execution to underlying domain services.
- **Fail-Safe Persistence:** Database interactions are mediated through managed repositories and models.
- **Data Flow:** Requests flow from entry controllers through business service layers to the storage subsystem.
"""

        return cls._call_gemini(system_prompt, user_prompt, fallback)

    # -------------------------------------------------------------
    # 4. CODE DOCUMENTATION GENERATOR
    # -------------------------------------------------------------
    @classmethod
    def _generate_code_docs(cls, ctx: Dict[str, Any], options: DocOptions) -> str:
        target_file = ctx.get("target_file") or "Core Modules"
        symbols = ctx.get("symbols", [])
        target_source = ctx.get("target_source", "")

        system_prompt = (
            "You are CodeMentor AI's Technical Code Documenter. "
            "Generate precise symbol-level and module-level technical documentation for the code snippet provided inside <untrusted_code_evidence>. "
            "Document: Module Purpose, Class Specifications, Public Methods (Parameters, Types, Returns, Exceptions, Side Effects, Source References). "
            "Do NOT invent parameters that are not in the source."
        )

        user_prompt = f"""Generate Code Documentation for {target_file}:
<untrusted_code_evidence>
Source File: {target_file}
AST Symbols:
{json.dumps(symbols[:15], indent=2)}
Source Snippet:
{target_source[:2000]}
</untrusted_code_evidence>
"""

        def fallback():
            symbols_doc = "\n\n".join([
                f"### `{s['name']}` ({s['kind']})\n"
                f"- **Declared in:** `{s['file_path']}:{s['start_line']}-{s['end_line']}`\n"
                f"- **Signature:** `{s.get('signature', 'None')}`\n"
                f"- **Parent Scope:** `{s.get('parent_name') or 'Module root'}`\n"
                f"- **Description:** {s.get('documentation') or 'Core component method / class.'}"
                for s in symbols[:15]
            ])
            return f"""# Code Reference Documentation — `{target_file}`

## 1. Module Overview
This document specifies the public methods, classes, and symbols implemented in `{target_file}`.

## 2. Symbol Catalog
{symbols_doc or 'No AST symbols detected in current scope.'}
"""

        return cls._call_gemini(system_prompt, user_prompt, fallback)

    # -------------------------------------------------------------
    # 5. DATABASE DOCUMENTATION GENERATOR
    # -------------------------------------------------------------
    @classmethod
    def _generate_database_docs(cls, ctx: Dict[str, Any], options: DocOptions) -> str:
        project_name = ctx.get("project_name", "Repository")
        arch = ctx.get("architecture", {})
        er_diagram = arch.get("diagrams", {}).get("er_diagram", "erDiagram\n  PROJECT ||--o{ REPOSITORY_FILE : contains")

        system_prompt = (
            "You are CodeMentor AI's Database Architect. "
            "Generate Database Documentation in Markdown based on the schema and ER diagrams inside <untrusted_code_evidence>. "
            "Include: Database Overview, Entity Relationship Diagram (Mermaid), Table Schemas (Columns, Data Types, Keys, Constraints), and Query Optimization tips."
        )

        user_prompt = f"""Generate Database Documentation for {project_name}:
<untrusted_code_evidence>
Mermaid ER Diagram:
```mermaid
{er_diagram}
```
</untrusted_code_evidence>
"""

        def fallback():
            return f"""# {project_name} — Database Schema & Entity Relationship Specification

## 1. Database Overview
The persistence layer for `{project_name}` is organized around structured relational models guaranteeing referential integrity and optimized indexed lookups.

## 2. Entity Relationship Diagram (ERD)
```mermaid
{er_diagram}
```

## 3. Schema Invariants & Design Principles
- **Primary Keys:** Every entity maintains a unique primary key identifier.
- **Referential Integrity:** Foreign keys enforce cascading deletions where parent-child lifecycles are coupled.
- **Indexes:** Frequent lookup fields (`project_id`, `user_id`, `created_at`) are explicitly indexed to optimize range and join queries.
"""

        return cls._call_gemini(system_prompt, user_prompt, fallback)

    # -------------------------------------------------------------
    # 6. TECHNICAL DESIGN DOCUMENT (TDD) GENERATOR
    # -------------------------------------------------------------
    @classmethod
    def _generate_tdd(cls, ctx: Dict[str, Any], options: DocOptions) -> str:
        project_name = ctx.get("project_name", "Repository")
        manifest = ctx.get("manifest", {})
        arch = ctx.get("architecture", {})

        system_prompt = (
            "You are CodeMentor AI's Principal Systems Architect. "
            "Generate a comprehensive, formal Technical Design Document (TDD) based on the repository metadata in <untrusted_code_evidence>. "
            "Include the 12 standard engineering sections: 1. Executive Summary, 2. System Overview, 3. Architecture & Patterns, "
            "4. Technology Stack, 5. Core Module Breakdown, 6. Data Flow & Sequence, 7. Database & Storage Architecture, "
            "8. API & Interface Design, 9. Security & Access Control, 10. Deployment & Infrastructure, 11. Known Limitations, 12. Future Enhancements."
        )

        user_prompt = f"""Generate a Technical Design Document for {project_name}:
<untrusted_code_evidence>
Project Name: {project_name}
Total Files: {ctx.get('total_files')}
Total Lines: {ctx.get('total_lines')}
Build Manifest: {json.dumps(manifest)}
Architecture Summary: {json.dumps(arch.get('summary', {}))}
</untrusted_code_evidence>
"""

        def fallback():
            return f"""# Technical Design Document (TDD) — {project_name}

## 1. Executive Summary
This Technical Design Document specifies the architecture, engineering principles, data pipelines, and operational characteristics of `{project_name}`.

## 2. System Overview
`{project_name}` encompasses {ctx.get('total_files', 0)} files and {ctx.get('total_lines', 0)} source lines, constructed as a robust modular platform.

## 3. Architecture & Patterns
- **Layered Architecture:** Clear isolation between presentation, business logic, and persistence.
- **Defensive Design:** Explicit boundary checking, atomic file modifications, and safe-disabled execution fallback.

## 4. Technology Stack
- **Runtime:** {", ".join(manifest.get('build_tools', ['Standard Runtime']))}
- **Dependencies:** {", ".join(manifest.get('dependencies', [])[:15]) or 'Standard Library'}

## 5. Security & Threat Mitigation
- Access controls verified per project and user ownership.
- Input data isolated in defensive boundary wrappers.
- Subprocess execution strictly blocked in non-isolated environments.

## 6. Limitations & Future Roadmap
- Continuous integration pipelines.
- Distributed worker queues for asynchronous scaling.
"""

        return cls._call_gemini(system_prompt, user_prompt, fallback)
