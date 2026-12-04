import os
import re
import sqlite3
from typing import List, Dict, Any, Tuple, Set, Optional
from app.architecture.architecture_models import ComponentData, RelationshipData


class DatabaseAnalyzer:
    """
    Extracts database schemas, tables, columns, primary keys, and foreign-key relationships
    from physical SQLite databases (.db, .sqlite, .sqlite3), standalone SQL DDL files,
    and SQL statements embedded inside Python source files.
    """

    TABLE_PATTERN = re.compile(
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([`\"\w\.]+)\s*\((.*?)\)",
        re.IGNORECASE | re.DOTALL,
    )
    FK_PATTERN = re.compile(
        r"FOREIGN\s+KEY\s*\(([`\"\w]+)\)\s*REFERENCES\s+([`\"\w\.]+)\s*\(([`\"\w]+)\)(?:\s+ON\s+DELETE\s+([A-Za-z]+))?",
        re.IGNORECASE,
    )
    ALTER_ADD_PATTERN = re.compile(
        r"ALTER\s+TABLE\s+([`\"\w\.]+)\s+ADD\s+(?:COLUMN\s+)?([`\"\w]+)\s+([A-Za-z0-9_]+)",
        re.IGNORECASE,
    )

    @classmethod
    def analyze_database(
        cls,
        files: List[Any],
        root_path: str,
        symbols: List[Any],
        relative_root: str = "",
    ) -> Tuple[List[ComponentData], List[RelationshipData]]:
        table_components: List[ComponentData] = []
        relationships: List[RelationshipData] = []
        known_tables: Dict[str, Dict[str, Any]] = {}
        raw_edges: Set[Tuple[str, str, str]] = set()

        # Step 1: Discover and inspect physical SQLite database files (.db, .sqlite, .sqlite3)
        physical_db_files = cls._find_sqlite_database_files(root_path)

        for db_abs_path in physical_db_files:
            rel_path = os.path.relpath(db_abs_path, root_path).replace("\\", "/")
            try:
                db_tables, db_fks = cls._inspect_physical_sqlite_database(db_abs_path, rel_path)
                for t_name, t_meta in db_tables.items():
                    if t_name not in known_tables:
                        known_tables[t_name] = t_meta

                for fk in db_fks:
                    src_key = f"table:{fk['source_table']}"
                    tgt_key = f"table:{fk['referenced_table']}"
                    edge = (src_key, tgt_key, fk["fk_column"])
                    if edge not in raw_edges:
                        raw_edges.add(edge)
                        relationships.append(
                            RelationshipData(
                                source_key=src_key,
                                target_key=tgt_key,
                                relationship_type="references",
                                evidence=fk,
                                confidence=1.0,
                            )
                        )
            except Exception:
                pass

        # Step 2: Inspect standalone SQL DDL files and Python source files for embedded DDL
        source_tables, source_fks = cls._extract_ddl_from_source_files(files, root_path)

        # Merge source extraction with physical tables
        for t_name, s_meta in source_tables.items():
            if t_name in known_tables:
                # Document verification and comparison
                phys_cols = {c["name"] for c in known_tables[t_name]["columns"]}
                src_cols = {c["name"] for c in s_meta["columns"]}
                diff = src_cols - phys_cols
                known_tables[t_name]["verification_status"] = "verified_against_physical_database"
                if diff:
                    known_tables[t_name]["schema_discrepancies"] = f"Columns in source not in DB: {sorted(list(diff))}"
            else:
                # Table defined in source but not in physical DB (e.g. schema definition without database file)
                s_meta["verification_status"] = "extracted_from_source_ddl"
                known_tables[t_name] = s_meta

        for fk in source_fks:
            src_key = f"table:{fk['source_table']}"
            tgt_key = f"table:{fk['referenced_table']}"
            edge = (src_key, tgt_key, fk["fk_column"])
            if edge not in raw_edges:
                raw_edges.add(edge)
                relationships.append(
                    RelationshipData(
                        source_key=src_key,
                        target_key=tgt_key,
                        relationship_type="references",
                        evidence=fk,
                        confidence=0.95,
                    )
                )

        # Step 3: Build ComponentData objects for all verified tables
        for t_name, t_meta in sorted(known_tables.items()):
            cols_summary = ", ".join(f"{c['name']} ({c['type']})" for c in t_meta.get("columns", [])[:4])
            pk_str = f" [PK: {', '.join(t_meta.get('primary_keys', []))}]" if t_meta.get("primary_keys") else ""
            desc = f"SQLite table `{t_name}` with {len(t_meta.get('columns', []))} columns{pk_str}. ({cols_summary}...)"

            table_components.append(
                ComponentData(
                    component_key=f"table:{t_name}",
                    component_name=t_name,
                    component_type="database_table",
                    file_path=t_meta.get("file_path"),
                    description=desc,
                    confidence=1.0,
                    metadata=t_meta,
                )
            )

        return table_components, relationships

    @classmethod
    def _find_sqlite_database_files(cls, root_path: str) -> List[str]:
        """Finds genuine SQLite database files by checking magic headers in read-only mode."""
        db_files: List[str] = []
        if not os.path.isdir(root_path):
            return db_files

        sqlite_magic = b"SQLite format 3\x00"

        for root, _, files in os.walk(root_path):
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext in (".db", ".sqlite", ".sqlite3"):
                    full_p = os.path.join(root, fname)
                    # Safety check: verify SQLite magic header without executing code
                    try:
                        with open(full_p, "rb") as bf:
                            header = bf.read(16)
                            if header == sqlite_magic:
                                db_files.append(full_p)
                    except Exception:
                        pass
        return db_files

    @classmethod
    def _inspect_physical_sqlite_database(
        cls, db_abs_path: str, rel_path: str
    ) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Inspects physical SQLite database in STRICT READ-ONLY MODE.
        Never modifies the database or runs arbitrary Python scripts.
        """
        tables: Dict[str, Dict[str, Any]] = {}
        fks: List[Dict[str, Any]] = []

        # Open in URI read-only mode to prevent any writes or modifications
        uri = f"file:{os.path.abspath(db_abs_path)}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
            table_names = [r[0] for r in cursor.fetchall()]

            for t_name in table_names:
                cursor.execute(f"PRAGMA table_info({t_name});")
                col_rows = cursor.fetchall()
                # col_rows: (cid, name, type, notnull, dflt_value, pk)
                columns: List[Dict[str, Any]] = []
                pks: List[str] = []

                for row in col_rows:
                    c_name = row[1]
                    c_type = (row[2] or "TEXT").upper()
                    is_pk = bool(row[5])
                    if is_pk:
                        pks.append(c_name)
                    columns.append({
                        "name": c_name,
                        "type": c_type,
                        "is_pk": is_pk,
                        "is_fk": False,
                        "nullable": not bool(row[3]),
                        "default": row[4],
                    })

                # Query foreign keys: (id, seq, table, from, to, on_update, on_delete, match)
                cursor.execute(f"PRAGMA foreign_key_list({t_name});")
                fk_rows = cursor.fetchall()
                for fk_row in fk_rows:
                    ref_table = fk_row[2]
                    from_col = fk_row[3]
                    to_col = fk_row[4]
                    on_delete = fk_row[6]

                    # Mark column as FK in table metadata
                    for c in columns:
                        if c["name"] == from_col:
                            c["is_fk"] = True

                    fks.append({
                        "source_table": t_name,
                        "fk_column": from_col,
                        "referenced_table": ref_table,
                        "referenced_column": to_col,
                        "on_delete": on_delete,
                        "source_file": rel_path,
                    })

                tables[t_name] = {
                    "table_name": t_name,
                    "database_type": "sqlite",
                    "file_path": rel_path,
                    "columns": columns,
                    "primary_keys": pks,
                    "foreign_keys": [
                        fk for fk in fks if fk["source_table"] == t_name
                    ],
                }
        finally:
            conn.close()

        return tables, fks

    @classmethod
    def _extract_table_blocks(cls, content: str) -> List[Tuple[str, str]]:
        """Extracts table name and full balanced body of CREATE TABLE statements."""
        results: List[Tuple[str, str]] = []
        for m in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([`\"\w\.]+)\s*\(", content, re.IGNORECASE):
            raw_table_name = m.group(1).replace("`", "").replace('"', "").split(".")[-1]
            start_idx = m.end() - 1  # at '('
            depth = 0
            end_idx = start_idx
            for i in range(start_idx, len(content)):
                if content[i] == '(':
                    depth += 1
                elif content[i] == ')':
                    depth -= 1
                    if depth == 0:
                        end_idx = i
                        break
            if depth == 0 and end_idx > start_idx:
                body = content[start_idx + 1:end_idx]
                results.append((raw_table_name, body))
        return results

    @classmethod
    def _split_column_definitions(cls, body: str) -> List[str]:
        """Splits column and constraint definitions by commas outside nested parentheses."""
        parts: List[str] = []
        curr: List[str] = []
        depth = 0
        for ch in body:
            if ch == '(':
                depth += 1
                curr.append(ch)
            elif ch == ')':
                depth -= 1
                curr.append(ch)
            elif ch == ',' and depth == 0:
                p = "".join(curr).strip()
                if p:
                    parts.append(p)
                curr = []
            else:
                curr.append(ch)
        if curr:
            p = "".join(curr).strip()
            if p:
                parts.append(p)
        return parts

    @classmethod
    def _extract_ddl_from_source_files(
        cls, files: List[Any], root_path: str
    ) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
        """Extracts SQL table definitions and foreign keys from .sql and .py source files."""
        tables: Dict[str, Dict[str, Any]] = {}
        fks: List[Dict[str, Any]] = []

        candidate_files = [
            f for f in files
            if (getattr(f, "language", "") or "").lower() in ("sql", "python")
            or os.path.splitext(getattr(f, "file_path", ""))[1].lower() in (".sql", ".py")
        ]

        for f in candidate_files:
            file_path = getattr(f, "file_path", "")
            if not file_path:
                continue

            full_path = os.path.join(root_path, file_path)
            if not os.path.isfile(full_path):
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as file_obj:
                    content = file_obj.read()
            except Exception:
                continue

            # Quick check if file contains CREATE TABLE
            if "CREATE TABLE" not in content.upper():
                continue

            # 1. Parse CREATE TABLE statements using balanced parenthesis extraction
            for raw_table_name, body in cls._extract_table_blocks(content):
                columns: List[Dict[str, Any]] = []
                pks: List[str] = []

                # Parse definitions inside table body
                col_defs = cls._split_column_definitions(body)
                for clean_line in col_defs:
                    clean_line = clean_line.strip().rstrip(",")
                    if not clean_line or clean_line.upper().startswith(("--", "/*", "CONSTRAINT")):
                        continue

                    # Table level foreign key
                    fk_match = cls.FK_PATTERN.search(clean_line)
                    if fk_match:
                        fk_col = fk_match.group(1).replace("`", "").replace('"', "")
                        ref_tbl = fk_match.group(2).replace("`", "").replace('"', "").split(".")[-1]
                        ref_col = fk_match.group(3).replace("`", "").replace('"', "")
                        on_del = fk_match.group(4) or "NO ACTION"

                        fks.append({
                            "source_table": raw_table_name,
                            "fk_column": fk_col,
                            "referenced_table": ref_tbl,
                            "referenced_column": ref_col,
                            "on_delete": on_del,
                            "source_file": file_path,
                        })
                        continue

                    # Table level PRIMARY KEY (id)
                    pk_table_match = re.match(r"^PRIMARY\s+KEY\s*\((.*?)\)", clean_line, re.IGNORECASE)
                    if pk_table_match:
                        pk_names = [x.strip().replace("`", "").replace('"', "") for x in pk_table_match.group(1).split(",")]
                        pks.extend(pk_names)
                        for c in columns:
                            if c["name"] in pk_names:
                                c["is_pk"] = True
                        continue

                    # Column declaration: <col_name> <type> [attributes...]
                    col_tokens = clean_line.split()
                    if len(col_tokens) >= 2:
                        col_name = col_tokens[0].replace("`", "").replace('"', "")
                        col_type = col_tokens[1].upper()
                        # Sanity check valid column name
                        if not re.match(r"^[A-Za-z0-9_]+$", col_name) or col_name.upper() in ("PRIMARY", "FOREIGN", "KEY", "CHECK", "UNIQUE"):
                            continue

                        is_col_pk = "PRIMARY" in clean_line.upper() and "KEY" in clean_line.upper()
                        if is_col_pk:
                            pks.append(col_name)

                        columns.append({
                            "name": col_name,
                            "type": col_type,
                            "is_pk": is_col_pk,
                            "is_fk": False,
                            "nullable": "NOT NULL" not in clean_line.upper(),
                            "default": None,
                        })

                if raw_table_name not in tables:
                    tables[raw_table_name] = {
                        "table_name": raw_table_name,
                        "database_type": "sqlite",
                        "file_path": file_path,
                        "columns": columns,
                        "primary_keys": pks,
                        "foreign_keys": [
                            fk for fk in fks if fk["source_table"] == raw_table_name
                        ],
                    }

            # 2. Parse ALTER TABLE ADD COLUMN statements
            for m_alter in cls.ALTER_ADD_PATTERN.finditer(content):
                alt_table = m_alter.group(1).replace("`", "").replace('"', "").split(".")[-1]
                alt_col = m_alter.group(2).replace("`", "").replace('"', "")
                alt_type = m_alter.group(3).upper()

                if alt_table in tables:
                    existing_cols = {c["name"] for c in tables[alt_table]["columns"]}
                    if alt_col not in existing_cols:
                        tables[alt_table]["columns"].append({
                            "name": alt_col,
                            "type": alt_type,
                            "is_pk": False,
                            "is_fk": False,
                            "nullable": True,
                            "default": None,
                        })

        return tables, fks
