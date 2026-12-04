import os
import re
from typing import List, Dict, Any, Tuple, Set, Optional
from app.architecture.architecture_models import ComponentData, RelationshipData


class DataFlowAnalyzer:
    """Analyzes data movement, mutation, and persistence paths across architecture tiers."""

    @classmethod
    def analyze_data_flow(
        cls,
        modules: List[ComponentData],
        classes: List[ComponentData],
        call_relationships: List[RelationshipData],
        files: List[Any],
        root_path: str,
        database_components: Optional[List[ComponentData]] = None,
    ) -> List[RelationshipData]:
        data_flows: List[RelationshipData] = []
        raw_edges: Set[Tuple[str, str, str]] = set()

        class_by_name = {c.component_name: c for c in classes}
        database_components = database_components or []
        table_names = {t.component_name for t in database_components}

        # 1. Inspect persistence read/writes in source code (e.g. File I/O, SQL, or highscore files)
        for c in classes:
            if not c.file_path:
                continue
            full_path = os.path.join(root_path, c.file_path)
            if not os.path.isfile(full_path):
                continue

            try:
                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    for idx, line in enumerate(f, start=1):
                        clean = line.strip()

                        # File writing / database persistence patterns
                        m_write = re.search(
                            r"(?:FileWriter|BufferedWriter|PrintWriter|FileOutputStream|save|write|persist|insert)\w*\s*\((.*?)\)",
                            clean,
                            re.IGNORECASE,
                        )
                        if m_write:
                            target = "storage:data_files"
                            edge = (c.component_key, target, "writes_to")
                            if edge not in raw_edges:
                                raw_edges.add(edge)
                                data_flows.append(
                                    RelationshipData(
                                        source_key=c.component_key,
                                        target_key=target,
                                        relationship_type="writes_to",
                                        evidence={
                                            "source_file": c.file_path,
                                            "line": idx,
                                            "statement": clean[:120],
                                            "description": f"`{c.component_name}` persists state to data store.",
                                        },
                                        confidence=0.9,
                                    )
                                )

                        # File reading / database fetch patterns
                        m_read = re.search(
                            r"(?:FileReader|BufferedReader|Scanner|FileInputStream|load|read|fetch|select)\w*\s*\((.*?)\)",
                            clean,
                            re.IGNORECASE,
                        )
                        if m_read:
                            target = "storage:data_files"
                            edge = (target, c.component_key, "reads_from")
                            if edge not in raw_edges:
                                raw_edges.add(edge)
                                data_flows.append(
                                    RelationshipData(
                                        source_key=target,
                                        target_key=c.component_key,
                                        relationship_type="reads_from",
                                        evidence={
                                            "source_file": c.file_path,
                                            "line": idx,
                                            "statement": clean[:120],
                                            "description": f"`{c.component_name}` loads state from data store.",
                                        },
                                        confidence=0.9,
                                    )
                                )
            except Exception:
                pass

        # 2. Inspect module-level database table operations (SQL queries and persistence)
        if table_names:
            module_by_stem = {
                os.path.splitext(os.path.basename(m.file_path or ""))[0]: m
                for m in modules
                if m.file_path
            }

            for f_item in files:
                f_path = getattr(f_item, "path", getattr(f_item, "file_path", ""))
                if not f_path:
                    continue
                full_path = os.path.join(root_path, f_path)
                if not os.path.isfile(full_path):
                    continue

                stem = os.path.splitext(os.path.basename(f_path))[0]
                mod_comp = module_by_stem.get(stem)
                src_key = mod_comp.component_key if mod_comp else f"module:{stem}"

                try:
                    with open(full_path, "r", encoding="utf-8", errors="replace") as f_obj:
                        file_text = f_obj.read()

                    for t_name in table_names:
                        target_key = f"table:{t_name}"
                        # Check write operations: INSERT, UPDATE, DELETE
                        w_match = re.search(
                            rf"(?:INSERT\s+(?:OR\s+\w+\s+)?INTO|UPDATE|DELETE\s+FROM)\s+{re.escape(t_name)}\b",
                            file_text,
                            re.IGNORECASE,
                        )
                        if w_match:
                            edge = (src_key, target_key, "writes")
                            if edge not in raw_edges:
                                raw_edges.add(edge)
                                data_flows.append(
                                    RelationshipData(
                                        source_key=src_key,
                                        target_key=target_key,
                                        relationship_type="writes",
                                        evidence={
                                            "source_file": f_path,
                                            "statement": f"Writes records to `{t_name}` table.",
                                            "description": f"Module `{stem}` persists data to `{t_name}` table.",
                                        },
                                        confidence=0.95,
                                    )
                                )

                        # Check read operations: SELECT ... FROM table, JOIN table
                        r_match = re.search(
                            rf"(?:SELECT\s+.*?\bFROM|FROM|JOIN)\s+.*?\b{re.escape(t_name)}\b",
                            file_text,
                            re.IGNORECASE,
                        )
                        if r_match:
                            edge = (src_key, target_key, "reads")
                            if edge not in raw_edges:
                                raw_edges.add(edge)
                                data_flows.append(
                                    RelationshipData(
                                        source_key=src_key,
                                        target_key=target_key,
                                        relationship_type="reads",
                                        evidence={
                                            "source_file": f_path,
                                            "statement": f"Queries records from `{t_name}` table.",
                                            "description": f"Module `{stem}` reads data from `{t_name}` table.",
                                        },
                                        confidence=0.9,
                                    )
                                )
                except Exception:
                    pass

        # 3. Lift call relationships into inter-tier data flow
        for rel in call_relationships:
            # If relation passes parameters/data between classes
            src_key = rel.source_key
            tgt_key = rel.target_key
            # Extract class names
            src_cls_name = src_key.split(":")[-1].split(".")[0]
            tgt_cls_name = tgt_key.split(":")[-1].split(".")[0]

            if src_cls_name in class_by_name and tgt_cls_name in class_by_name and src_cls_name != tgt_cls_name:
                src_comp = class_by_name[src_cls_name]
                tgt_comp = class_by_name[tgt_cls_name]

                edge = (src_comp.component_key, tgt_comp.component_key, "data_flow")
                if edge not in raw_edges:
                    raw_edges.add(edge)
                    stmt = rel.evidence.get("statement", "")
                    data_flows.append(
                        RelationshipData(
                            source_key=src_comp.component_key,
                            target_key=tgt_comp.component_key,
                            relationship_type="data_flow",
                            evidence={
                                "source_file": src_comp.file_path,
                                "line": rel.evidence.get("line", 1),
                                "statement": stmt,
                                "description": f"Data transfer from `{src_cls_name}` to `{tgt_cls_name}` via `{stmt}`.",
                            },
                            confidence=0.85,
                        )
                    )

        return data_flows
