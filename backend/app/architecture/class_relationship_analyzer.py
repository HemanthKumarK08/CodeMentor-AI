import os
import re
from typing import List, Dict, Any, Tuple, Optional, Set
from app.architecture.architecture_models import ComponentData, RelationshipData
from app.parsing.parser_factory import ParserFactory


class ClassRelationshipAnalyzer:
    """Analyzes AST symbols and source text to construct verified class hierarchies and structural relationships."""

    JAVA_RESERVED = {
        "package", "import", "return", "throw", "case", "break", "continue",
        "new", "super", "this", "class", "interface", "enum", "void", "final",
        "static", "public", "private", "protected", "true", "false", "null",
        "try", "catch", "finally", "while", "for", "if", "else", "switch",
        "default", "synchronized", "volatile", "transient", "native", "strictfp"
    }

    PRIMITIVE_TYPES = {
        "int", "double", "float", "boolean", "char", "byte", "short", "long",
        "void", "String", "int[]", "byte[]", "char[]", "String[]", "boolean[]",
        "number", "string", "any", "unknown", "never"
    }

    @classmethod
    def analyze_classes(
        cls,
        files: List[Any],
        root_path: str,
        symbols: List[Any],  # RepositorySymbol models
    ) -> Tuple[List[ComponentData], List[RelationshipData]]:
        class_components: List[ComponentData] = []
        relationships: List[RelationshipData] = []

        # Map files and symbols
        class_symbols = [s for s in symbols if getattr(s, "symbol_type", "") in ("class", "interface", "enum")]
        methods_by_class: Dict[str, List[str]] = {}
        for s in symbols:
            parent = getattr(s, "parent_symbol", "")
            s_type = getattr(s, "symbol_type", "")
            if parent and s_type in ("method", "constructor"):
                methods_by_class.setdefault(parent, []).append(getattr(s, "symbol_name", ""))

        known_classes: Dict[str, ComponentData] = {}

        # 1. Extract class components
        for cs in class_symbols:
            c_name = getattr(cs, "symbol_name", "")
            f_path = getattr(cs.file, "file_path", "") if hasattr(cs, "file") and cs.file else getattr(cs, "file_path", "")
            if not f_path:
                # Find matching file in files list
                f_id = getattr(cs, "repository_file_id", None)
                for f in files:
                    if getattr(f, "id", None) == f_id:
                        f_path = getattr(f, "file_path", "")
                        break

            c_key = f"{f_path}:{c_name}" if f_path else c_name
            c_type = getattr(cs, "symbol_type", "class")
            methods = methods_by_class.get(c_name, [])

            # Detect language
            lang = getattr(cs, "language", "") or ""
            if not lang:
                for f in files:
                    if getattr(f, "file_path", "") == f_path:
                        lang = getattr(f, "language", "") or ""
                        break
            if not lang and f_path:
                ext = os.path.splitext(f_path)[1].lower()
                lang_map = {".java": "java", ".py": "python", ".ts": "typescript", ".tsx": "tsx", ".js": "javascript"}
                lang = lang_map.get(ext, "")

            # Parse file AST / text for extends, implements, fields
            full_path = os.path.join(root_path, f_path) if f_path else ""
            extends_class, implements_list, fields = cls._inspect_class_source(full_path, c_name, lang)

            desc = f"{c_type.title()} {c_name} with {len(methods)} declared method(s)."

            comp = ComponentData(
                component_key=c_key,
                component_name=c_name,
                component_type=c_type,
                file_path=f_path,
                start_line=getattr(cs, "start_line", 1),
                end_line=getattr(cs, "end_line", 1),
                description=desc,
                confidence=1.0,
                metadata={
                    "methods": methods[:15],
                    "fields": fields,
                    "extends": extends_class,
                    "implements": implements_list,
                },
            )
            class_components.append(comp)
            known_classes[c_name] = comp

        # 2. Extract relationships between classes
        raw_edges: Set[Tuple[str, str, str]] = set()

        for comp in class_components:
            src_key = comp.component_key
            extends_cls = comp.metadata.get("extends")
            implements_list = comp.metadata.get("implements", [])
            fields = comp.metadata.get("fields", [])

            # Inheritance (extends)
            if extends_cls:
                target_key = known_classes[extends_cls].component_key if extends_cls in known_classes else f"external:{extends_cls}"
                edge_tuple = (src_key, target_key, "extends")
                if edge_tuple not in raw_edges:
                    raw_edges.add(edge_tuple)
                    relationships.append(
                        RelationshipData(
                            source_key=src_key,
                            target_key=target_key,
                            relationship_type="extends",
                            evidence={
                                "source_file": comp.file_path,
                                "line": comp.start_line,
                                "statement": f"class {comp.component_name} extends {extends_cls}",
                            },
                            confidence=1.0,
                        )
                    )

            # Interface implementation (implements)
            for imp in implements_list:
                target_key = known_classes[imp].component_key if imp in known_classes else f"external:{imp}"
                edge_tuple = (src_key, target_key, "implements")
                if edge_tuple not in raw_edges:
                    raw_edges.add(edge_tuple)
                    relationships.append(
                        RelationshipData(
                            source_key=src_key,
                            target_key=target_key,
                            relationship_type="implements",
                            evidence={
                                "source_file": comp.file_path,
                                "line": comp.start_line,
                                "statement": f"implements {imp}",
                            },
                            confidence=1.0,
                        )
                    )

            # Composition (field of type known class)
            for f_name, f_type, f_line in fields:
                # Strip generics e.g. List<Obstacle> -> Obstacle
                clean_type = re.sub(r"^.*?<([A-Za-z0-9_]+)>.*$", r"\1", f_type).strip()
                if clean_type in known_classes and clean_type != comp.component_name:
                    target_comp = known_classes[clean_type]
                    edge_tuple = (src_key, target_comp.component_key, "contains")
                    if edge_tuple not in raw_edges:
                        raw_edges.add(edge_tuple)
                        relationships.append(
                            RelationshipData(
                                source_key=src_key,
                                target_key=target_comp.component_key,
                                relationship_type="contains",
                                evidence={
                                    "source_file": comp.file_path,
                                    "line": f_line,
                                    "statement": f"{f_type} {f_name}",
                                },
                                confidence=0.95,
                            )
                        )

        return class_components, relationships

    @classmethod
    def _inspect_class_source(
        cls, full_path: str, class_name: str, language: str = ""
    ) -> Tuple[Optional[str], List[str], List[Tuple[str, str, int]]]:
        extends_class: Optional[str] = None
        implements_list: List[str] = []
        fields: List[Tuple[str, str, int]] = []

        if not os.path.isfile(full_path):
            return extends_class, implements_list, fields

        try:
            with open(full_path, "rb") as f:
                source_bytes = f.read()
        except Exception:
            return extends_class, implements_list, fields

        lang_key = language.lower() if language else ""
        if not lang_key:
            ext = os.path.splitext(full_path)[1].lower()
            lang_key = {"java": "java", ".java": "java", ".py": "python", ".ts": "typescript", ".tsx": "tsx", ".js": "javascript"}.get(ext, "")

        parser = ParserFactory.create_parser(lang_key) if lang_key else None
        if parser:
            try:
                tree = parser.parse(source_bytes)
                if lang_key == "java":
                    return cls._inspect_java_ast(tree.root_node, class_name)
                elif lang_key == "python":
                    return cls._inspect_python_ast(tree.root_node, class_name)
                elif lang_key in ("typescript", "tsx", "javascript"):
                    return cls._inspect_ts_ast(tree.root_node, class_name)
            except Exception:
                pass

        # Fallback to robust regex parser with strict keyword rejection
        return cls._inspect_with_regex(source_bytes.decode("utf-8", errors="replace"), class_name)

    @classmethod
    def _inspect_java_ast(
        cls, root_node: Any, class_name: str
    ) -> Tuple[Optional[str], List[str], List[Tuple[str, str, int]]]:
        extends_class: Optional[str] = None
        implements_list: List[str] = []
        fields: List[Tuple[str, str, int]] = []

        def find_target_class(node: Any) -> Optional[Any]:
            if node.type in ("class_declaration", "interface_declaration", "enum_declaration"):
                for child in node.children:
                    if child.type == "identifier" and child.text.decode("utf-8") == class_name:
                        return node
            for child in node.children:
                res = find_target_class(child)
                if res:
                    return res
            return None

        target_node = find_target_class(root_node)
        if not target_node:
            return extends_class, implements_list, fields

        for child in target_node.children:
            if child.type == "superclass":
                for sc in child.children:
                    if sc.type in ("type_identifier", "scoped_type_identifier"):
                        extends_class = sc.text.decode("utf-8")
                        break
            elif child.type == "super_interfaces":
                for si in child.children:
                    if si.type == "type_list":
                        for t in si.children:
                            if t.type in ("type_identifier", "scoped_type_identifier"):
                                implements_list.append(t.text.decode("utf-8"))
            elif child.type == "class_body":
                for member in child.children:
                    if member.type == "field_declaration":
                        f_type = None
                        f_name = None
                        line_no = member.start_point.row + 1
                        for fc in member.children:
                            if fc.type in ("type_identifier", "integral_type", "floating_point_type", "boolean_type"):
                                f_type = fc.text.decode("utf-8")
                            elif fc.type == "generic_type":
                                for gc in fc.children:
                                    if gc.type == "type_arguments":
                                        for tc in gc.children:
                                            if tc.type in ("type_identifier", "scoped_type_identifier"):
                                                f_type = tc.text.decode("utf-8")
                                                break
                                if not f_type:
                                    f_type = fc.text.decode("utf-8")
                            elif fc.type == "variable_declarator":
                                for vc in fc.children:
                                    if vc.type == "identifier":
                                        f_name = vc.text.decode("utf-8")
                                        break
                        if f_name and f_type:
                            if f_name not in cls.JAVA_RESERVED and f_type not in cls.JAVA_RESERVED:
                                fields.append((f_name, f_type, line_no))

        return extends_class, implements_list, fields

    @classmethod
    def _inspect_python_ast(
        cls, root_node: Any, class_name: str
    ) -> Tuple[Optional[str], List[str], List[Tuple[str, str, int]]]:
        extends_class: Optional[str] = None
        implements_list: List[str] = []
        fields: List[Tuple[str, str, int]] = []

        def find_class(node: Any) -> Optional[Any]:
            if node.type == "class_definition":
                for c in node.children:
                    if c.type == "identifier" and c.text.decode("utf-8") == class_name:
                        return node
            for c in node.children:
                res = find_class(c)
                if res:
                    return res
            return None

        c_node = find_class(root_node)
        if not c_node:
            return extends_class, implements_list, fields

        for child in c_node.children:
            if child.type == "argument_list":
                for arg in child.children:
                    if arg.type == "identifier":
                        base_name = arg.text.decode("utf-8")
                        if base_name != "object":
                            if not extends_class:
                                extends_class = base_name
                            else:
                                implements_list.append(base_name)
            elif child.type == "block":
                for stmt in child.children:
                    # Class-level assignment: attr = ClassName()
                    if stmt.type == "expression_statement":
                        for sub in stmt.children:
                            if sub.type == "assignment":
                                id_node = sub.children[0] if sub.children else None
                                val_node = sub.children[-1] if len(sub.children) > 2 else None
                                if id_node and id_node.type == "identifier" and val_node and val_node.type == "call":
                                    call_func = val_node.children[0] if val_node.children else None
                                    if call_func and call_func.type == "identifier":
                                        f_name = id_node.text.decode("utf-8")
                                        f_type = call_func.text.decode("utf-8")
                                        fields.append((f_name, f_type, stmt.start_point.row + 1))
                    # def __init__(self): self.field = ClassName()
                    elif stmt.type == "function_definition":
                        is_init = False
                        for fc in stmt.children:
                            if fc.type == "identifier" and fc.text.decode("utf-8") == "__init__":
                                is_init = True
                                break
                        if is_init:
                            for fc in stmt.children:
                                if fc.type == "block":
                                    for body_stmt in fc.children:
                                        if body_stmt.type == "expression_statement":
                                            for sub in body_stmt.children:
                                                if sub.type == "assignment":
                                                    lhs = sub.children[0] if sub.children else None
                                                    rhs = sub.children[-1] if len(sub.children) > 2 else None
                                                    if lhs and lhs.type == "attribute" and rhs and rhs.type == "call":
                                                        attr_name = lhs.children[-1].text.decode("utf-8") if len(lhs.children) > 2 else ""
                                                        call_target = rhs.children[0].text.decode("utf-8") if rhs.children else ""
                                                        if attr_name and call_target:
                                                            fields.append((attr_name, call_target, body_stmt.start_point.row + 1))

        return extends_class, implements_list, fields

    @classmethod
    def _inspect_ts_ast(
        cls, root_node: Any, class_name: str
    ) -> Tuple[Optional[str], List[str], List[Tuple[str, str, int]]]:
        extends_class: Optional[str] = None
        implements_list: List[str] = []
        fields: List[Tuple[str, str, int]] = []

        def find_class(node: Any) -> Optional[Any]:
            if node.type in ("class_declaration", "abstract_class_declaration"):
                for c in node.children:
                    if c.type in ("type_identifier", "identifier") and c.text.decode("utf-8") == class_name:
                        return node
            for c in node.children:
                res = find_class(c)
                if res:
                    return res
            return None

        c_node = find_class(root_node)
        if not c_node:
            return extends_class, implements_list, fields

        for child in c_node.children:
            if child.type == "class_heritage":
                for h in child.children:
                    if h.type == "extends_clause":
                        for sc in h.children:
                            if sc.type in ("type_identifier", "identifier"):
                                extends_class = sc.text.decode("utf-8")
                    elif h.type == "implements_clause":
                        for sc in h.children:
                            if sc.type in ("type_identifier", "identifier"):
                                implements_list.append(sc.text.decode("utf-8"))
            elif child.type == "class_body":
                for member in child.children:
                    if member.type in ("field_definition", "public_field_definition", "property_definition"):
                        f_name = None
                        f_type = None
                        line_no = member.start_point.row + 1
                        for mc in member.children:
                            if mc.type in ("property_identifier", "identifier"):
                                f_name = mc.text.decode("utf-8")
                            elif mc.type == "type_annotation":
                                for tc in mc.children:
                                    if tc.type in ("type_identifier", "generic_type"):
                                        f_type = tc.text.decode("utf-8")
                        if f_name and f_type and f_name not in cls.JAVA_RESERVED:
                            fields.append((f_name, f_type, line_no))

        return extends_class, implements_list, fields

    @classmethod
    def _inspect_with_regex(
        cls, source_code: str, class_name: str
    ) -> Tuple[Optional[str], List[str], List[Tuple[str, str, int]]]:
        extends_class = None
        implements_list: List[str] = []
        fields: List[Tuple[str, str, int]] = []

        lines = source_code.splitlines()
        in_target_class = False
        brace_depth = 0
        method_depth = 0

        for idx, line in enumerate(lines, start=1):
            clean = line.strip()

            # Track class declaration
            if not in_target_class:
                if re.search(rf"\b(?:class|interface|enum)\s+{re.escape(class_name)}\b", clean):
                    in_target_class = True
                    brace_depth = 0
                    method_depth = 0

                    m_ext = re.search(r"\bextends\s+([A-Za-z0-9_]+)", clean)
                    if m_ext:
                        extends_class = m_ext.group(1)

                    m_imp = re.search(r"\bimplements\s+([A-Za-z0-9_,\s]+)", clean)
                    if m_imp:
                        raw_imps = m_imp.group(1).split("{")[0]
                        implements_list = [i.strip() for i in raw_imps.split(",") if i.strip()]

            if in_target_class:
                open_braces = clean.count("{")
                close_braces = clean.count("}")

                # Detect method enter / exit
                if brace_depth == 1 and "(" in clean and ")" in clean and not clean.startswith("//"):
                    if "{" in clean or ";" not in clean:
                        method_depth += 1

                # Parse field declarations only at class body level (brace_depth == 1 and method_depth == 0)
                if brace_depth == 1 and method_depth == 0:
                    # e.g. `private final PlayerCar playerCar;` or `private List<Obstacle> obstacles;`
                    m_field = re.match(
                        r"^\s*(?:private|protected|public)?\s*(?:final|static)?\s*([A-Za-z0-9_<>]+)\s+([A-Za-z0-9_]+)\s*(?:=.*?)?;",
                        clean,
                    )
                    if m_field:
                        f_type = m_field.group(1)
                        f_name = m_field.group(2)
                        if f_name not in cls.JAVA_RESERVED and f_type not in cls.JAVA_RESERVED and f_type not in cls.PRIMITIVE_TYPES:
                            fields.append((f_name, f_type, idx))

                brace_depth += (open_braces - close_braces)
                if method_depth > 0:
                    method_depth += (open_braces - close_braces)
                    if method_depth < 0:
                        method_depth = 0

                if brace_depth <= 0 and (open_braces > 0 or close_braces > 0):
                    in_target_class = False

        return extends_class, implements_list, fields
