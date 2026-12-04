import os
import re
from typing import List, Dict, Any, Tuple, Set, Optional
from app.architecture.architecture_models import ComponentData, RelationshipData
from app.parsing.parser_factory import ParserFactory


class CallGraphAnalyzer:
    """Extracts function/method call graphs, caller-callee edges, and application entry points."""

    JAVA_CONTROL_KEYWORDS = {
        "if", "for", "while", "switch", "catch", "new", "super", "this", "return",
        "throw", "synchronized", "assert"
    }

    @classmethod
    def analyze_call_graph(
        cls,
        files: List[Any],
        root_path: str,
        symbols: List[Any],
    ) -> Tuple[List[ComponentData], List[RelationshipData], List[ComponentData]]:
        call_components: List[ComponentData] = []
        relationships: List[RelationshipData] = []
        entry_points: List[ComponentData] = []

        # Filter function/method symbols
        callable_symbols = [
            s for s in symbols if getattr(s, "symbol_type", "") in ("function", "method", "constructor", "async_function")
        ]

        callable_by_name: Dict[str, List[ComponentData]] = {}
        callable_by_fqcn: Dict[str, ComponentData] = {}

        # 1. Create components for callables
        for cs in callable_symbols:
            name = getattr(cs, "symbol_name", "")
            parent = getattr(cs, "parent_symbol", "")
            f_path = getattr(cs.file, "file_path", "") if hasattr(cs, "file") and cs.file else getattr(cs, "file_path", "")
            if not f_path:
                f_id = getattr(cs, "repository_file_id", None)
                for f in files:
                    if getattr(f, "id", None) == f_id:
                        f_path = getattr(f, "file_path", "")
                        break

            full_name = f"{parent}.{name}" if parent else name
            c_key = f"{f_path}:{full_name}" if f_path else full_name
            is_entry = name == "main" or (name in ("start", "run") and "Main" in (parent or ""))

            comp = ComponentData(
                component_key=c_key,
                component_name=full_name,
                component_type="method" if parent else "function",
                file_path=f_path,
                start_line=getattr(cs, "start_line", 1),
                end_line=getattr(cs, "end_line", 1),
                description=f"{'Entry point ' if is_entry else ''}{getattr(cs, 'symbol_type', 'callable').title()} `{full_name}` in `{f_path}`.",
                confidence=1.0,
                metadata={
                    "name": name,
                    "parent_symbol": parent,
                    "is_entry_point": is_entry,
                },
            )
            call_components.append(comp)
            callable_by_name.setdefault(name, []).append(comp)
            callable_by_fqcn[full_name] = comp
            if is_entry:
                entry_points.append(comp)

        # 2. Build index of class fields for receiver type resolution
        class_fields: Dict[str, Dict[str, str]] = {}
        known_class_names: Set[str] = set()
        for s in symbols:
            if getattr(s, "symbol_type", "") in ("class", "interface"):
                known_class_names.add(getattr(s, "symbol_name", ""))

        # Group callables by file
        callables_by_file: Dict[str, List[ComponentData]] = {}
        for c in call_components:
            if c.file_path:
                callables_by_file.setdefault(c.file_path, []).append(c)

        # 3. Extract and resolve calls
        raw_edges: Set[Tuple[str, str]] = set()

        for rel_file, comp_list in callables_by_file.items():
            full_path = os.path.join(root_path, rel_file)
            if not os.path.isfile(full_path):
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    file_lines = f.readlines()
            except Exception:
                continue

            # Detect language
            ext = os.path.splitext(rel_file)[1].lower()
            lang = {"java": "java", ".java": "java", ".py": "python", ".ts": "typescript", ".tsx": "tsx", ".js": "javascript"}.get(ext, "")

            # Index fields declared in this file
            file_fields = cls._index_file_fields(file_lines, lang)

            for comp in comp_list:
                try:
                    s_line = max(1, comp.start_line or 1)
                    e_line = min(len(file_lines), comp.end_line or len(file_lines))
                    body_lines = file_lines[s_line - 1 : e_line]

                    parent_class = comp.metadata.get("parent_symbol", "")
                    fields_for_caller = file_fields.get(parent_class, {})

                    # Extract local variables inside method for resolution
                    local_vars = cls._extract_local_vars(body_lines, lang)
                    combined_vars = {**fields_for_caller, **local_vars}

                    extracted_calls = cls._extract_calls_from_lines(body_lines, s_line, lang)

                    for recv, called_name, line_no, raw_stmt in extracted_calls:
                        if called_name in cls.JAVA_CONTROL_KEYWORDS:
                            continue

                        target_comp: Optional[ComponentData] = None

                        # Case A: Constructor invocation e.g. new GameFrame()
                        if recv == "new":
                            # Target constructor of called_name
                            fqcn_ctor = f"{called_name}.{called_name}"
                            if fqcn_ctor in callable_by_fqcn:
                                target_comp = callable_by_fqcn[fqcn_ctor]
                            elif f"{called_name}.<init>" in callable_by_fqcn:
                                target_comp = callable_by_fqcn[f"{called_name}.<init>"]
                            elif called_name in callable_by_name:
                                for cand in callable_by_name[called_name]:
                                    if cand.metadata.get("parent_symbol") == called_name:
                                        target_comp = cand
                                        break

                        # Case B: Static call on known class e.g. CollisionManager.hasCollision()
                        elif recv and recv in known_class_names:
                            target_fqcn = f"{recv}.{called_name}"
                            if target_fqcn in callable_by_fqcn:
                                target_comp = callable_by_fqcn[target_fqcn]

                        # Case C: Method call on receiver with known type e.g. playerCar.update()
                        elif recv and recv in combined_vars:
                            recv_type = combined_vars[recv]
                            target_fqcn = f"{recv_type}.{called_name}"
                            if target_fqcn in callable_by_fqcn:
                                target_comp = callable_by_fqcn[target_fqcn]
                            elif called_name in callable_by_name:
                                for cand in callable_by_name[called_name]:
                                    if cand.metadata.get("parent_symbol") == recv_type:
                                        target_comp = cand
                                        break

                        # Case D: Bare invocation or this.method() e.g. initGame(), this.update()
                        elif (not recv or recv in ("this", "self")) and parent_class:
                            target_fqcn = f"{parent_class}.{called_name}"
                            if target_fqcn in callable_by_fqcn:
                                target_comp = callable_by_fqcn[target_fqcn]

                        # Case E: Candidate fallback with scope preference (same file > candidate list)
                        if not target_comp and called_name in callable_by_name:
                            candidates = callable_by_name[called_name]
                            # Same file match
                            for cand in candidates:
                                if cand.file_path == comp.file_path:
                                    target_comp = cand
                                    break
                            if not target_comp and len(candidates) == 1:
                                target_comp = candidates[0]

                        # Add relationship if resolved
                        if target_comp and comp.component_key != target_comp.component_key:
                            edge = (comp.component_key, target_comp.component_key)
                            if edge not in raw_edges:
                                raw_edges.add(edge)
                                is_recursive = comp.component_name == target_comp.component_name
                                relationships.append(
                                    RelationshipData(
                                        source_key=comp.component_key,
                                        target_key=target_comp.component_key,
                                        relationship_type="calls",
                                        evidence={
                                            "source_file": rel_file,
                                            "line": line_no,
                                            "statement": raw_stmt[:100],
                                            "is_recursive": is_recursive,
                                        },
                                        confidence=0.95 if recv else 0.85,
                                    )
                                )
                except Exception:
                    pass

        return call_components, relationships, entry_points

    @classmethod
    def _index_file_fields(cls, lines: List[str], language: str) -> Dict[str, Dict[str, str]]:
        """Extracts field mappings: {class_name: {var_name: type_name}} from file lines."""
        mapping: Dict[str, Dict[str, str]] = {}
        current_class = ""
        for line in lines:
            clean = line.strip()
            # Detect class header
            m_cls = re.match(r"^\s*(?:public|protected|private)?\s*(?:final|abstract)?\s*class\s+([A-Za-z0-9_]+)", clean)
            if m_cls:
                current_class = m_cls.group(1)
                mapping.setdefault(current_class, {})
                continue

            if current_class and (";" in clean or "=" in clean):
                # Java field
                m_f = re.match(r"^\s*(?:private|protected|public)?\s*(?:final|static)?\s*([A-Za-z0-9_<>]+)\s+([A-Za-z0-9_]+)\s*(?:=.*?)?;", clean)
                if m_f:
                    f_type = re.sub(r"^.*?<([A-Za-z0-9_]+)>.*$", r"\1", m_f.group(1))
                    f_name = m_f.group(2)
                    mapping[current_class][f_name] = f_type
        return mapping

    @classmethod
    def _extract_local_vars(cls, body_lines: List[str], language: str) -> Dict[str, str]:
        """Extracts local variables within a method body: {var_name: type_name}."""
        locals_map: Dict[str, str] = {}
        for line in body_lines:
            clean = line.strip()
            # Java: Type var = new Type(...) or Type var;
            m = re.match(r"^\s*([A-Z][A-Za-z0-9_]*)\s+([a-z][A-Za-z0-9_]*)\s*(?:=\s*(?:new\s+([A-Z][A-Za-z0-9_]*)|[^;]+))?;", clean)
            if m:
                t_name = m.group(3) or m.group(1)
                v_name = m.group(2)
                locals_map[v_name] = t_name
            # Python: var = ClassName(...)
            elif language == "python":
                m_py = re.match(r"^\s*([a-z_][a-z0-9_]*)\s*=\s*([A-Z][A-Za-z0-9_]*)\(", clean)
                if m_py:
                    locals_map[m_py.group(1)] = m_py.group(2)
        return locals_map

    @classmethod
    def _extract_calls_from_lines(
        cls, body_lines: List[str], start_offset: int, language: str
    ) -> List[Tuple[Optional[str], str, int, str]]:
        """Extracts call invocations: (receiver, method_name, line_no, raw_statement)."""
        calls: List[Tuple[Optional[str], str, int, str]] = []

        for offset, line in enumerate(body_lines):
            line_no = start_offset + offset
            clean = line.strip()
            if not clean or clean.startswith("//") or clean.startswith("#"):
                continue

            # 1. Constructor instantiation: new ClassName(...)
            for m_new in re.finditer(r"\bnew\s+([A-Za-z0-9_]+)\s*\(", clean):
                calls.append(("new", m_new.group(1), line_no, clean))

            # 2. Receiver-call: receiver.method(...)
            for m_call in re.finditer(r"\b([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)\s*\(", clean):
                recv = m_call.group(1)
                m_name = m_call.group(2)
                if recv not in ("System", "Math", "Arrays", "Collections", "Objects"):
                    calls.append((recv, m_name, line_no, clean))

            # 3. Direct/Bare call: method(...)
            for m_bare in re.finditer(r"(?<![\w\.])([A-Za-z0-9_]+)\s*\(", clean):
                m_name = m_bare.group(1)
                if m_name not in cls.JAVA_CONTROL_KEYWORDS and m_name != "new":
                    calls.append((None, m_name, line_no, clean))

        return calls
