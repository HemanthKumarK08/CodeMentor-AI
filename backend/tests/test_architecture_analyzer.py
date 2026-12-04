import os
import tempfile
import pytest
from app.architecture.module_detector import ModuleDetector
from app.architecture.dependency_analyzer import DependencyAnalyzer
from app.architecture.class_relationship_analyzer import ClassRelationshipAnalyzer
from app.architecture.call_graph_analyzer import CallGraphAnalyzer
from app.architecture.data_flow_analyzer import DataFlowAnalyzer
from app.architecture.route_analyzer import RouteAnalyzer
from app.architecture.database_analyzer import DatabaseAnalyzer
from app.architecture.diagram_generator import DiagramGenerator
from app.architecture.architecture_analyzer import ArchitectureAnalyzer


class MockFile:
    def __init__(self, file_path: str, language: str, line_count: int = 10, file_id: int = 1):
        self.id = file_id
        self.file_path = file_path
        self.language = language
        self.line_count = line_count


class MockSymbol:
    def __init__(self, name: str, symbol_type: str, file_path: str, start_line: int, end_line: int, parent: str = None, file_id: int = 1):
        self.symbol_name = name
        self.symbol_type = symbol_type
        self.file_path = file_path
        self.repository_file_id = file_id
        self.start_line = start_line
        self.end_line = end_line
        self.parent_symbol = parent
        self.file = MockFile(file_path, "Java", line_count=end_line, file_id=file_id)


def test_module_detector_with_packages():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create Java file with declared package
        src_dir = os.path.join(tmpdir, "src", "engine")
        os.makedirs(src_dir, exist_ok=True)
        file_path = os.path.join(src_dir, "GameLoop.java")
        with open(file_path, "w") as f:
            f.write("package engine;\n\npublic class GameLoop {}\n")

        files = [MockFile("src/engine/GameLoop.java", "Java", 10)]
        modules = ModuleDetector.detect_modules(files, tmpdir)

        assert len(modules) == 1
        assert modules[0].component_name == "engine"
        assert modules[0].component_type == "package"
        assert modules[0].metadata["tier"] == "controller"


def test_dependency_analyzer_and_cycle_detection():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create circular dependency between pkgA and pkgB
        dir_a = os.path.join(tmpdir, "src", "pkgA")
        dir_b = os.path.join(tmpdir, "src", "pkgB")
        os.makedirs(dir_a, exist_ok=True)
        os.makedirs(dir_b, exist_ok=True)

        with open(os.path.join(dir_a, "ClassA.java"), "w") as f:
            f.write("package pkgA;\nimport pkgB.ClassB;\npublic class ClassA {}\n")

        with open(os.path.join(dir_b, "ClassB.java"), "w") as f:
            f.write("package pkgB;\nimport pkgA.ClassA;\npublic class ClassB {}\n")

        files = [
            MockFile("src/pkgA/ClassA.java", "Java", 10, file_id=1),
            MockFile("src/pkgB/ClassB.java", "Java", 10, file_id=2),
        ]
        modules = ModuleDetector.detect_modules(files, tmpdir)
        rels, cycles, metrics = DependencyAnalyzer.analyze_dependencies(files, tmpdir, modules)

        assert len(rels) >= 2
        assert metrics["circular_dependencies_count"] >= 1
        assert len(cycles) >= 1


def test_class_relationship_inheritance_and_composition():
    with tempfile.TemporaryDirectory() as tmpdir:
        ui_dir = os.path.join(tmpdir, "src", "ui")
        model_dir = os.path.join(tmpdir, "src", "model")
        os.makedirs(ui_dir, exist_ok=True)
        os.makedirs(model_dir, exist_ok=True)

        # Base class
        with open(os.path.join(model_dir, "Vehicle.java"), "w") as f:
            f.write("package model;\npublic class Vehicle {}\n")

        # Child class extending Vehicle
        with open(os.path.join(model_dir, "Car.java"), "w") as f:
            f.write("package model;\npublic class Car extends Vehicle implements Movable {}\n")

        # Container class
        with open(os.path.join(ui_dir, "Stage.java"), "w") as f:
            f.write("package ui;\nimport model.Car;\npublic class Stage {\n    private Car car;\n}\n")

        files = [
            MockFile("src/model/Vehicle.java", "Java", 5, 1),
            MockFile("src/model/Car.java", "Java", 5, 2),
            MockFile("src/ui/Stage.java", "Java", 10, 3),
        ]
        symbols = [
            MockSymbol("Vehicle", "class", "src/model/Vehicle.java", 2, 2, file_id=1),
            MockSymbol("Car", "class", "src/model/Car.java", 2, 2, file_id=2),
            MockSymbol("Stage", "class", "src/ui/Stage.java", 3, 5, file_id=3),
        ]

        comps, rels = ClassRelationshipAnalyzer.analyze_classes(files, tmpdir, symbols)
        assert len(comps) == 3

        ext_rel = [r for r in rels if r.relationship_type == "extends"]
        assert len(ext_rel) == 1
        assert "Car" in ext_rel[0].source_key
        assert "Vehicle" in ext_rel[0].target_key

        comp_rel = [r for r in rels if r.relationship_type == "contains"]
        assert len(comp_rel) == 1
        assert "Stage" in comp_rel[0].source_key
        assert "Car" in comp_rel[0].target_key


def test_call_graph_and_entry_point():
    with tempfile.TemporaryDirectory() as tmpdir:
        main_dir = os.path.join(tmpdir, "src", "main")
        os.makedirs(main_dir, exist_ok=True)
        with open(os.path.join(main_dir, "Main.java"), "w") as f:
            f.write("package main;\npublic class Main {\n    public static void main(String[] args) {\n        initGame();\n    }\n    public static void initGame() {}\n}\n")

        files = [MockFile("src/main/Main.java", "Java", 10, 1)]
        symbols = [
            MockSymbol("Main", "class", "src/main/Main.java", 2, 8, file_id=1),
            MockSymbol("main", "method", "src/main/Main.java", 3, 5, parent="Main", file_id=1),
            MockSymbol("initGame", "method", "src/main/Main.java", 6, 6, parent="Main", file_id=1),
        ]

        callable_comps, call_rels, entry_points = CallGraphAnalyzer.analyze_call_graph(files, tmpdir, symbols)
        assert len(entry_points) == 1
        assert entry_points[0].component_name == "Main.main"
        assert len(call_rels) == 1
        assert call_rels[0].relationship_type == "calls"


def test_route_and_database_analyzers():
    with tempfile.TemporaryDirectory() as tmpdir:
        api_file = os.path.join(tmpdir, "api.py")
        with open(api_file, "w") as f:
            f.write("from fastapi import APIRouter\nrouter = APIRouter()\n@router.get('/health')\ndef health(): pass\n")

        sql_file = os.path.join(tmpdir, "schema.sql")
        with open(sql_file, "w") as f:
            f.write("CREATE TABLE users (id INT PRIMARY KEY);\nCREATE TABLE orders (id INT, user_id INT, FOREIGN KEY (user_id) REFERENCES users(id));\n")

        files = [
            MockFile("api.py", "Python", 10, 1),
            MockFile("schema.sql", "SQL", 10, 2),
        ]

        routes, route_rels = RouteAnalyzer.analyze_routes(files, tmpdir)
        assert len(routes) == 1
        assert routes[0].component_name == "GET /health"

        tables, table_rels = DatabaseAnalyzer.analyze_database(files, tmpdir, [])
        assert len(tables) == 2
        assert len(table_rels) == 1
        assert table_rels[0].relationship_type == "references"


def test_diagram_generator_sanitization_and_unsupported_handling():
    # When no route components are provided, api_routes must report supported=False
    diagrams = DiagramGenerator.generate_all_diagrams(
        modules=[],
        classes=[],
        call_components=[],
        entry_points=[],
        module_relationships=[],
        class_relationships=[],
        call_relationships=[],
        data_flow_relationships=[],
        route_components=[],
        database_components=[],
        database_relationships=[],
    )

    assert diagrams["api_routes"].supported is False
    assert "No backend REST API" in diagrams["api_routes"].reason_unsupported
    assert diagrams["database_er"].supported is False
    assert "No SQL schema" in diagrams["database_er"].reason_unsupported
