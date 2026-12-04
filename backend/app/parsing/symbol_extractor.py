import re
from typing import List, Optional, Tuple
from tree_sitter import Node
from app.parsing.parsing_models import ExtractedSymbol


class SymbolExtractor:
    """Extracts structured symbols and source ranges from Tree-sitter AST nodes."""

    @classmethod
    def extract_symbols(
        cls,
        root_node: Node,
        source_code: str,
        language: str,
        file_path: str,
    ) -> List[ExtractedSymbol]:
        lang = language.lower()
        if lang == "python":
            return cls._extract_python(root_node, source_code, file_path)
        elif lang in ("javascript", "typescript", "tsx"):
            return cls._extract_js_ts(root_node, source_code, lang, file_path)
        elif lang == "java":
            return cls._extract_java(root_node, source_code, file_path)
        elif lang == "sql":
            return cls._extract_sql(root_node, source_code, file_path)
        return []

    # ---------------------------------------------------------
    # PYTHON EXTRACTOR
    # ---------------------------------------------------------
    @classmethod
    def _extract_python(cls, root_node: Node, source_code: str, file_path: str) -> List[ExtractedSymbol]:
        symbols: List[ExtractedSymbol] = []
        imports: List[str] = []

        # First collect imports
        for child in root_node.children:
            if child.type in ("import_statement", "import_from_statement"):
                imports.append(child.text.decode("utf-8", errors="replace").strip())

        def visit(node: Node, parent_class: Optional[str] = None):
            target_node = node
            # If decorated, the definition is inside decorated_definition
            if node.type == "decorated_definition":
                for sub in node.children:
                    if sub.type in ("function_definition", "async_function_definition", "class_definition"):
                        target_node = sub
                        break

            if target_node.type in ("function_definition", "async_function_definition"):
                name = None
                is_async = target_node.type == "async_function_definition" or any(c.type == "async" for c in target_node.children)
                for child in target_node.children:
                    if child.type == "identifier":
                        name = child.text.decode("utf-8", errors="replace")
                        break

                if name:
                    is_method = parent_class is not None
                    sym_type = "method" if is_method else ("async_function" if is_async else "function")
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type=sym_type,
                            language="python",
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            parent_symbol=parent_class,
                            imports=imports,
                        )
                    )
                return  # Don't recurse into nested functions for top-level listing

            elif target_node.type == "class_definition":
                class_name = None
                body_node = None
                for child in target_node.children:
                    if child.type == "identifier":
                        class_name = child.text.decode("utf-8", errors="replace")
                    elif child.type == "block":
                        body_node = child

                if class_name:
                    symbols.append(
                        ExtractedSymbol(
                            name=class_name,
                            symbol_type="class",
                            language="python",
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            parent_symbol=parent_class,
                            imports=imports,
                        )
                    )

                    if body_node:
                        for body_child in body_node.children:
                            visit(body_child, parent_class=class_name)
                return

            for child in node.children:
                visit(child, parent_class=parent_class)

        for child in root_node.children:
            visit(child)

        return symbols

    # ---------------------------------------------------------
    # JAVASCRIPT / TYPESCRIPT / TSX EXTRACTOR
    # ---------------------------------------------------------
    @classmethod
    def _extract_js_ts(cls, root_node: Node, source_code: str, language: str, file_path: str) -> List[ExtractedSymbol]:
        symbols: List[ExtractedSymbol] = []
        imports: List[str] = []

        for child in root_node.children:
            if child.type in ("import_statement", "export_statement"):
                text = child.text.decode("utf-8", errors="replace").strip()
                if text.startswith("import"):
                    imports.append(text)

        def visit(node: Node, parent_class: Optional[str] = None):
            # Unwrap export_statement if wrapping a declaration
            actual_node = node
            if node.type == "export_statement":
                for sub in node.children:
                    if sub.type in (
                        "function_declaration",
                        "class_declaration",
                        "interface_declaration",
                        "type_alias_declaration",
                        "enum_declaration",
                        "lexical_declaration",
                        "variable_declaration",
                    ):
                        actual_node = sub
                        break

            # 1. function_declaration
            if actual_node.type == "function_declaration":
                name = None
                for child in actual_node.children:
                    if child.type == "identifier":
                        name = child.text.decode("utf-8", errors="replace")
                        break
                if name:
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type="function",
                            language=language,
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            parent_symbol=parent_class,
                            imports=imports,
                        )
                    )
                return

            # 2. class_declaration
            elif actual_node.type == "class_declaration":
                class_name = None
                body_node = None
                for child in actual_node.children:
                    if child.type in ("identifier", "type_identifier"):
                        class_name = child.text.decode("utf-8", errors="replace")
                    elif child.type == "class_body":
                        body_node = child

                if class_name:
                    symbols.append(
                        ExtractedSymbol(
                            name=class_name,
                            symbol_type="class",
                            language=language,
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            parent_symbol=parent_class,
                            imports=imports,
                        )
                    )
                    if body_node:
                        for body_child in body_node.children:
                            visit(body_child, parent_class=class_name)
                return

            # 3. method_definition
            elif actual_node.type in ("method_definition", "public_field_definition"):
                name = None
                for child in actual_node.children:
                    if child.type in ("property_identifier", "identifier"):
                        name = child.text.decode("utf-8", errors="replace")
                        break
                if name and parent_class:
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type="method",
                            language=language,
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            parent_symbol=parent_class,
                            imports=imports,
                        )
                    )
                return

            # 4. interface_declaration (TypeScript)
            elif actual_node.type == "interface_declaration":
                name = None
                for child in actual_node.children:
                    if child.type == "type_identifier":
                        name = child.text.decode("utf-8", errors="replace")
                        break
                if name:
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type="interface",
                            language=language,
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            imports=imports,
                        )
                    )
                return

            # 5. type_alias_declaration (TypeScript)
            elif actual_node.type == "type_alias_declaration":
                name = None
                for child in actual_node.children:
                    if child.type == "type_identifier":
                        name = child.text.decode("utf-8", errors="replace")
                        break
                if name:
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type="type_alias",
                            language=language,
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            imports=imports,
                        )
                    )
                return

            # 6. enum_declaration (TypeScript)
            elif actual_node.type == "enum_declaration":
                name = None
                for child in actual_node.children:
                    if child.type == "identifier":
                        name = child.text.decode("utf-8", errors="replace")
                        break
                if name:
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type="enum",
                            language=language,
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            imports=imports,
                        )
                    )
                return

            # 7. Variable declarations containing callable definitions (const handler = () => {})
            elif actual_node.type in ("lexical_declaration", "variable_declaration"):
                for declarator in actual_node.children:
                    if declarator.type == "variable_declarator":
                        name = None
                        is_func = False
                        for sub in declarator.children:
                            if sub.type == "identifier":
                                name = sub.text.decode("utf-8", errors="replace")
                            elif sub.type in ("arrow_function", "function_expression"):
                                is_func = True
                        if name and is_func:
                            symbols.append(
                                ExtractedSymbol(
                                    name=name,
                                    symbol_type="function",
                                    language=language,
                                    file_path=file_path,
                                    start_line=node.start_point.row + 1,
                                    end_line=node.end_point.row + 1,
                                    source_text=node.text.decode("utf-8", errors="replace"),
                                    parent_symbol=parent_class,
                                    imports=imports,
                                )
                            )
                return

            for child in node.children:
                visit(child, parent_class=parent_class)

        for child in root_node.children:
            visit(child)

        return symbols

    # ---------------------------------------------------------
    # JAVA EXTRACTOR
    # ---------------------------------------------------------
    @classmethod
    def _extract_java(cls, root_node: Node, source_code: str, file_path: str) -> List[ExtractedSymbol]:
        symbols: List[ExtractedSymbol] = []
        imports: List[str] = []

        for child in root_node.children:
            if child.type == "import_declaration":
                imports.append(child.text.decode("utf-8", errors="replace").strip())

        def visit(node: Node, parent_class: Optional[str] = None):
            if node.type in ("class_declaration", "interface_declaration", "enum_declaration"):
                name = None
                body_node = None
                sym_type = "class" if node.type == "class_declaration" else ("interface" if node.type == "interface_declaration" else "enum")
                for child in node.children:
                    if child.type == "identifier":
                        name = child.text.decode("utf-8", errors="replace")
                    elif child.type in ("class_body", "interface_body", "enum_body"):
                        body_node = child

                if name:
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type=sym_type,
                            language="java",
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            parent_symbol=parent_class,
                            imports=imports,
                        )
                    )
                    if body_node:
                        for body_child in body_node.children:
                            visit(body_child, parent_class=name)
                return

            elif node.type in ("method_declaration", "constructor_declaration"):
                name = None
                for child in node.children:
                    if child.type == "identifier":
                        name = child.text.decode("utf-8", errors="replace")
                        break
                if name:
                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type="method" if node.type == "method_declaration" else "constructor",
                            language="java",
                            file_path=file_path,
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            source_text=node.text.decode("utf-8", errors="replace"),
                            parent_symbol=parent_class,
                            imports=imports,
                        )
                    )
                return

            for child in node.children:
                visit(child, parent_class=parent_class)

        for child in root_node.children:
            visit(child)

        return symbols

    # ---------------------------------------------------------
    # SQL EXTRACTOR
    # ---------------------------------------------------------
    @classmethod
    def _extract_sql(cls, root_node: Node, source_code: str, file_path: str) -> List[ExtractedSymbol]:
        symbols: List[ExtractedSymbol] = []

        for child in root_node.children:
            if child.type == "statement":
                stmt_text = child.text.decode("utf-8", errors="replace").strip()
                if not stmt_text:
                    continue

                # Determine statement type and name
                sub_type = None
                target_name = None

                for sub in child.children:
                    if sub.type in ("create_table", "create_table_statement"):
                        sub_type = "sql_table"
                        # Search for table name in create_table children
                        for n in sub.children:
                            if n.type in ("identifier", "object_reference", "table_reference"):
                                target_name = n.text.decode("utf-8", errors="replace")
                                break
                    elif sub.type in ("create_view", "create_view_statement"):
                        sub_type = "sql_view"
                        for n in sub.children:
                            if n.type in ("identifier", "object_reference"):
                                target_name = n.text.decode("utf-8", errors="replace")
                                break
                    elif sub.type in ("create_index", "create_index_statement"):
                        sub_type = "sql_index"
                        for n in sub.children:
                            if n.type in ("identifier", "object_reference"):
                                target_name = n.text.decode("utf-8", errors="replace")
                                break
                    elif sub.type in ("select", "select_statement"):
                        sub_type = "sql_select"
                    elif sub.type in ("insert", "insert_statement"):
                        sub_type = "sql_insert"
                    elif sub.type in ("update", "update_statement"):
                        sub_type = "sql_update"
                    elif sub.type in ("delete", "delete_statement"):
                        sub_type = "sql_delete"

                if not sub_type:
                    sub_type = "sql_statement"

                if not target_name:
                    # Heuristic name: first 3 words of statement uppercase
                    words = stmt_text.split()[:4]
                    target_name = " ".join(words).upper()

                symbols.append(
                    ExtractedSymbol(
                        name=target_name,
                        symbol_type=sub_type,
                        language="sql",
                        file_path=file_path,
                        start_line=child.start_point.row + 1,
                        end_line=child.end_point.row + 1,
                        source_text=stmt_text,
                    )
                )

        # Fallback regex statement extraction if tree-sitter parsed 0 statements
        if not symbols and source_code.strip():
            symbols = cls._fallback_sql_statements(source_code, file_path)

        return symbols

    @classmethod
    def _fallback_sql_statements(cls, source_code: str, file_path: str) -> List[ExtractedSymbol]:
        """Fallback splitter using semicolon statement boundaries if AST produces no statements."""
        symbols: List[ExtractedSymbol] = []
        lines = source_code.splitlines()
        current_lines: List[str] = []
        start_line = 1

        for idx, line in enumerate(lines, start=1):
            if not current_lines:
                start_line = idx
            current_lines.append(line)

            trimmed = line.strip()
            if trimmed.endswith(";"):
                stmt_text = "\n".join(current_lines).strip()
                if stmt_text:
                    match = re.search(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([`\"\w.]+)", stmt_text, re.IGNORECASE)
                    if match:
                        name = match.group(1).replace("`", "").replace('"', '')
                        sym_type = "sql_table"
                    else:
                        first_words = stmt_text.split()[:3]
                        name = " ".join(first_words).upper()
                        sym_type = "sql_statement"

                    symbols.append(
                        ExtractedSymbol(
                            name=name,
                            symbol_type=sym_type,
                            language="sql",
                            file_path=file_path,
                            start_line=start_line,
                            end_line=idx,
                            source_text=stmt_text,
                        )
                    )
                current_lines = []

        if current_lines:
            stmt_text = "\n".join(current_lines).strip()
            if stmt_text:
                symbols.append(
                    ExtractedSymbol(
                        name="SQL STATEMENT",
                        symbol_type="sql_statement",
                        language="sql",
                        file_path=file_path,
                        start_line=start_line,
                        end_line=len(lines),
                        source_text=stmt_text,
                    )
                )

        return symbols
