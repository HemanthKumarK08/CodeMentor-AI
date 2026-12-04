import os
import tempfile
import sqlite3
import pytest
from app.architecture.root_resolver import RootResolver
from app.architecture.module_detector import ModuleDetector
from app.architecture.dependency_analyzer import DependencyAnalyzer
from app.architecture.database_analyzer import DatabaseAnalyzer
from app.architecture.diagram_generator import DiagramGenerator
from app.architecture.architecture_models import ComponentData, RelationshipData


class MockFile:
    def __init__(self, file_path: str, language: str = "", line_count: int = 10, file_size_bytes: int = 100):
        self.file_path = file_path
        self.language = language
        self.line_count = line_count
        self.file_size_bytes = file_size_bytes


def test_root_resolver_nested_python_app():
    """Verifies that a nested application wrapper is correctly resolved to the inner app root."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create outer README
        with open(os.path.join(tmpdir, "README.md"), "w") as f:
            f.write("# Outer Repository\n")
        
        # Create inner application
        inner_dir = os.path.join(tmpdir, "my_app")
        os.makedirs(inner_dir, exist_ok=True)
        with open(os.path.join(inner_dir, "main.py"), "w") as f:
            f.write("def main(): pass\nif __name__ == '__main__': main()\n")
        with open(os.path.join(inner_dir, "requirements.txt"), "w") as f:
            f.write("fastapi\n")
        with open(os.path.join(inner_dir, "service.py"), "w") as f:
            f.write("def do_work(): pass\n" * 50)

        files = [
            MockFile("README.md", "Markdown", 10),
            MockFile("my_app/main.py", "Python", 20),
            MockFile("my_app/requirements.txt", "Plain Text", 2),
            MockFile("my_app/service.py", "Python", 50),
        ]

        info = RootResolver.resolve_application_root(files, tmpdir)
        assert info.is_nested is True
        assert info.relative_root == "my_app"
        assert "main.py" in info.entry_point_files
        assert "requirements.txt" in info.manifest_files
        assert info.is_ambiguous is False


def test_root_resolver_standard_java_project():
    """Verifies that a standard Java project root is preserved as ''."""
    with tempfile.TemporaryDirectory() as tmpdir:
        with open(os.path.join(tmpdir, "pom.xml"), "w") as f:
            f.write("<project></project>\n")
        src_dir = os.path.join(tmpdir, "src", "main", "java")
        os.makedirs(src_dir, exist_ok=True)
        with open(os.path.join(src_dir, "Main.java"), "w") as f:
            f.write("public class Main { public static void main(String[] args) {} }\n")

        files = [
            MockFile("pom.xml", "XML", 20),
            MockFile("src/main/java/Main.java", "Java", 10),
        ]

        info = RootResolver.resolve_application_root(files, tmpdir)
        assert info.is_nested is False
        assert info.relative_root == ""


def test_root_resolver_ambiguous_monorepo():
    """Verifies that a monorepo with multiple top-level apps detects ambiguity and retains root."""
    files = [
        MockFile("frontend/package.json", "JSON", 10),
        MockFile("frontend/src/App.tsx", "TypeScript", 50),
        MockFile("frontend/src/main.tsx", "TypeScript", 10),
        MockFile("backend/requirements.txt", "Plain Text", 10),
        MockFile("backend/main.py", "Python", 50),
    ]

    info = RootResolver.resolve_application_root(files, "/mock/repo")
    assert info.is_ambiguous is True
    assert info.relative_root == ""


def test_sqlite_schema_extraction_physical_db():
    """Verifies read-only extraction of SQLite schema from a physical .db file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("CREATE TABLE roles (id INTEGER PRIMARY KEY, role_name TEXT NOT NULL);")
        cur.execute("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role_id INTEGER NOT NULL,
                email TEXT UNIQUE,
                FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE
            );
        """)
        conn.commit()
        conn.close()

        files = [MockFile("test.db", "Binary", 0)]
        tables, rels = DatabaseAnalyzer.analyze_database(files, tmpdir, [])

        assert len(tables) == 2
        table_names = {t.component_name for t in tables}
        assert table_names == {"roles", "users"}

        users_table = next(t for t in tables if t.component_name == "users")
        col_names = {c["name"] for c in users_table.metadata["columns"]}
        assert "id" in col_names
        assert "role_id" in col_names
        assert "email" in col_names

        # Foreign key verification
        assert len(rels) == 1
        assert rels[0].source_key == "table:users"
        assert rels[0].target_key == "table:roles"
        assert rels[0].evidence["fk_column"] == "role_id"


def test_database_erd_mermaid_generation():
    """Verifies that DiagramGenerator outputs actual column types and foreign keys in ERD."""
    tables = [
        ComponentData(
            component_key="table:authors",
            component_name="authors",
            component_type="database_table",
            metadata={
                "columns": [
                    {"name": "id", "type": "INTEGER", "is_pk": True, "is_fk": False},
                    {"name": "name", "type": "TEXT", "is_pk": False, "is_fk": False},
                ]
            },
        ),
        ComponentData(
            component_key="table:books",
            component_name="books",
            component_type="database_table",
            metadata={
                "columns": [
                    {"name": "id", "type": "INTEGER", "is_pk": True, "is_fk": False},
                    {"name": "author_id", "type": "INTEGER", "is_pk": False, "is_fk": True},
                    {"name": "title", "type": "TEXT", "is_pk": False, "is_fk": False},
                ]
            },
        ),
    ]

    relationships = [
        RelationshipData(
            source_key="table:books",
            target_key="table:authors",
            relationship_type="references",
            evidence={"fk_column": "author_id"},
        )
    ]

    erd = DiagramGenerator._generate_database_erd(tables, relationships)
    assert erd.supported is True
    assert "erDiagram" in erd.mermaid_source
    assert "integer id PK" in erd.mermaid_source
    assert "integer author_id FK" in erd.mermaid_source
    assert 'authors ||--o{ books : "author_id"' in erd.mermaid_source
    assert "string id PK" not in erd.mermaid_source


def test_dynamic_data_flow_not_hardcoded():
    """Verifies that Data Flow diagram adapts dynamically to repository components."""
    modules = [
        ComponentData(component_key="module:main", component_name="main", component_type="module", metadata={"tier": "entry"}),
        ComponentData(component_key="module:engine", component_name="interview_engine", component_type="module", metadata={"tier": "controller"}),
        ComponentData(component_key="module:db", component_name="database", component_type="module", metadata={"tier": "persistence"}),
    ]

    diag = DiagramGenerator._generate_data_flow(
        modules=modules,
        classes=[],
        data_flow_relationships=[],
        database_components=[],
        entry_points=[ComponentData(component_key="ep:main", component_name="main", component_type="function")],
    )

    assert diag.supported is True
    # Verify no CarRacingGame artifacts exist
    assert "GamePanel" not in diag.mermaid_source
    assert "PlayerCar" not in diag.mermaid_source
    assert "Obstacle" not in diag.mermaid_source
    assert "ScoreManager" not in diag.mermaid_source
    assert "highscores.txt" not in diag.mermaid_source
    # Verify dynamic modules exist
    assert "main" in diag.mermaid_source
    assert "interview_engine" in diag.mermaid_source


def test_duplicate_class_disambiguation_in_class_diagram():
    """Verifies that duplicate class names across different files are disambiguated with file labels."""
    classes = [
        ComponentData(
            component_key="interview_system/main.py:InterviewApp",
            component_name="InterviewApp",
            component_type="class",
            file_path="interview_system/main.py",
            start_line=150,
            metadata={"methods": ["__init__", "build_ui"]},
        ),
        ComponentData(
            component_key="interview_system/edit.py:InterviewApp",
            component_name="InterviewApp",
            component_type="class",
            file_path="interview_system/edit.py",
            start_line=92,
            metadata={"methods": ["__init__", "_lbl"]},
        ),
        ComponentData(
            component_key="interview_system/interview_engine.py:InterviewSession",
            component_name="InterviewSession",
            component_type="class",
            file_path="interview_system/interview_engine.py",
            start_line=814,
            metadata={"methods": ["__init__"]},
        ),
    ]

    diag = DiagramGenerator._generate_class_diagram(classes, [])
    assert diag.supported is True
    assert 'InterviewApp_main["InterviewApp (main.py)"]' in diag.mermaid_source
    assert 'InterviewApp_edit["InterviewApp (edit.py)"]' in diag.mermaid_source
    assert "InterviewSession" in diag.mermaid_source
    assert "ModernApp" not in diag.mermaid_source
    assert len(diag.nodes) == 3

    # Check node labels and file paths
    node_main = next(n for n in diag.nodes if n.id == "InterviewApp_main")
    assert node_main.label == "InterviewApp (main.py)"
    assert node_main.file_path == "interview_system/main.py"

    node_edit = next(n for n in diag.nodes if n.id == "InterviewApp_edit")
    assert node_edit.label == "InterviewApp (edit.py)"
    assert node_edit.file_path == "interview_system/edit.py"


def test_module_dependencies_cycle_indicators():
    """Verifies that bidirectional import cycles are exposed with cycle indicators."""
    modules = [
        ComponentData(component_key="module:admin", component_name="admin", component_type="module"),
        ComponentData(component_key="module:question_import", component_name="question_import", component_type="module"),
        ComponentData(component_key="module:database", component_name="database", component_type="module"),
    ]

    # Bidirectional cycle between admin and question_import, normal import to database
    relationships = [
        RelationshipData(source_key="module:admin", target_key="module:question_import", relationship_type="imports"),
        RelationshipData(source_key="module:question_import", target_key="module:admin", relationship_type="imports"),
        RelationshipData(source_key="module:admin", target_key="module:database", relationship_type="imports"),
    ]

    diag = DiagramGenerator._generate_module_dependencies(modules, relationships)
    assert diag.supported is True
    assert len(diag.edges) == 3
    # Two edges in the cycle must have the cycle indicator
    cycle_edges = [e for e in diag.edges if "cycle" in e.label]
    assert len(cycle_edges) == 2
    # Normal edge must not have cycle indicator
    normal_edges = [e for e in diag.edges if e.label == "imports"]
    assert len(normal_edges) == 1


def test_data_flow_all_seven_tables_with_verified_ops():
    """Verifies that Data Flow diagram includes all 7 tables with verified operations."""
    modules = [
        ComponentData(component_key="module:admin", component_name="admin", component_type="module", metadata={"tier": "domain"}),
        ComponentData(component_key="module:auth", component_name="auth", component_type="module", metadata={"tier": "controller"}),
        ComponentData(component_key="module:feedback_engine", component_name="feedback_engine", component_type="module", metadata={"tier": "controller"}),
        ComponentData(component_key="module:question_import", component_name="question_import", component_type="module", metadata={"tier": "persistence"}),
    ]
    classes = [
        ComponentData(component_key="class:InterviewApp", component_name="InterviewApp", component_type="class", file_path="main.py", start_line=150),
        ComponentData(component_key="class:InterviewSession", component_name="InterviewSession", component_type="class", file_path="interview_engine.py", start_line=814),
    ]
    tables = [
        ComponentData(component_key=f"table:{name}", component_name=name, component_type="database_table")
        for name in ["activities", "admins", "questions", "results", "roles", "settings", "students"]
    ]
    data_flows = [
        RelationshipData(source_key="module:auth", target_key="table:students", relationship_type="writes"),
        RelationshipData(source_key="module:auth", target_key="table:admins", relationship_type="writes"),
        RelationshipData(source_key="module:admin", target_key="table:questions", relationship_type="writes"),
        RelationshipData(source_key="module:admin", target_key="table:roles", relationship_type="writes"),
        RelationshipData(source_key="module:feedback_engine", target_key="table:results", relationship_type="writes"),
        RelationshipData(source_key="module:admin", target_key="table:settings", relationship_type="reads"),
    ]

    diag = DiagramGenerator._generate_data_flow(
        modules=modules,
        classes=classes,
        data_flow_relationships=data_flows,
        database_components=tables,
    )

    assert diag.supported is True
    # All 7 tables must be present in mermaid_source
    for t_name in ["activities", "admins", "questions", "results", "roles", "settings", "students"]:
        assert f"df_table_{t_name}" in diag.mermaid_source
    # question_import must be present
    assert "df_question_import" in diag.mermaid_source
    # Reads and writes should be distinguished
    assert "-->|writes|" in diag.mermaid_source
    assert "-.->|reads|" in diag.mermaid_source
