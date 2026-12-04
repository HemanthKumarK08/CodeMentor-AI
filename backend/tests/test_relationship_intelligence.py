import os
import tempfile
import pytest
from app.architecture.class_relationship_analyzer import ClassRelationshipAnalyzer
from app.architecture.dependency_analyzer import DependencyAnalyzer
from app.architecture.call_graph_analyzer import CallGraphAnalyzer
from app.architecture.module_detector import ModuleDetector


class MockFile:
    def __init__(self, file_path, language="Java", line_count=10, file_id=1):
        self.id = file_id
        self.file_path = file_path
        self.language = language
        self.line_count = line_count


class MockSymbol:
    def __init__(self, name, symbol_type, file_path, start_line, end_line, parent=None, file_id=1):
        self.symbol_name = name
        self.symbol_type = symbol_type
        self.file_path = file_path
        self.repository_file_id = file_id
        self.start_line = start_line
        self.end_line = end_line
        self.parent_symbol = parent
        self.file = MockFile(file_path, "Java", line_count=end_line, file_id=file_id)


def test_no_false_fields_from_keywords_or_methods():
    """Verify package, return statements, and local variables are NOT extracted as class fields."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = os.path.join(tmpdir, "src", "engine")
        os.makedirs(src_dir, exist_ok=True)
        collision_path = os.path.join(src_dir, "CollisionManager.java")

        code = """package engine;

public class CollisionManager {
    private CollisionManager() {}

    public static boolean hasCollision() {
        return false;
    }
}
"""
        with open(collision_path, "w") as f:
            f.write(code)

        files = [MockFile("src/engine/CollisionManager.java", "Java", 10, 1)]
        symbols = [
            MockSymbol("CollisionManager", "class", "src/engine/CollisionManager.java", 3, 9, file_id=1),
            MockSymbol("hasCollision", "method", "src/engine/CollisionManager.java", 6, 8, parent="CollisionManager", file_id=1),
        ]

        comps, rels = ClassRelationshipAnalyzer.analyze_classes(files, tmpdir, symbols)
        assert len(comps) == 1
        comp = comps[0]

        extracted_fields = comp.metadata.get("fields", [])
        field_names = [f[0] for f in extracted_fields]

        # Verify neither 'engine', 'package', 'false', nor 'return' are extracted as fields
        assert "engine" not in field_names
        assert "package" not in field_names
        assert "false" not in field_names
        assert "return" not in field_names
        assert len(extracted_fields) == 0

        # No bogus relationships
        assert len(rels) == 0


def test_receiver_aware_call_disambiguation():
    """Verify calls with receivers resolve to receiver's declared class rather than arbitrary candidates."""
    with tempfile.TemporaryDirectory() as tmpdir:
        src_dir = os.path.join(tmpdir, "src", "ui")
        os.makedirs(src_dir, exist_ok=True)
        game_panel_path = os.path.join(src_dir, "GamePanel.java")

        code = """package ui;

import model.PlayerCar;
import model.Obstacle;

public class GamePanel {
    private PlayerCar playerCar;
    private Obstacle obstacle;

    public void updateGame() {
        playerCar.update();
        obstacle.update();
    }
}
"""
        with open(game_panel_path, "w") as f:
            f.write(code)

        files = [
            MockFile("src/ui/GamePanel.java", "Java", 15, 1),
            MockFile("src/model/PlayerCar.java", "Java", 10, 2),
            MockFile("src/model/Obstacle.java", "Java", 10, 3),
        ]

        symbols = [
            MockSymbol("GamePanel", "class", "src/ui/GamePanel.java", 6, 14, file_id=1),
            MockSymbol("updateGame", "method", "src/ui/GamePanel.java", 10, 13, parent="GamePanel", file_id=1),
            MockSymbol("PlayerCar", "class", "src/model/PlayerCar.java", 1, 10, file_id=2),
            MockSymbol("update", "method", "src/model/PlayerCar.java", 5, 8, parent="PlayerCar", file_id=2),
            MockSymbol("Obstacle", "class", "src/model/Obstacle.java", 1, 10, file_id=3),
            MockSymbol("update", "method", "src/model/Obstacle.java", 5, 8, parent="Obstacle", file_id=3),
        ]

        call_comps, call_rels, entry_points = CallGraphAnalyzer.analyze_call_graph(files, tmpdir, symbols)

        # There should be two calls from GamePanel.updateGame
        # 1 to PlayerCar.update
        # 1 to Obstacle.update
        targets = [r.target_key for r in call_rels if "updateGame" in r.source_key]
        assert any("PlayerCar.update" in t for t in targets), f"Missing PlayerCar.update in {targets}"
        assert any("Obstacle.update" in t for t in targets), f"Missing Obstacle.update in {targets}"


def test_dependency_analyzer_references_across_modules():
    """Verify DependencyAnalyzer detects references between modules even with same-package or wildcards."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ui_dir = os.path.join(tmpdir, "src", "ui")
        model_dir = os.path.join(tmpdir, "src", "model")
        os.makedirs(ui_dir, exist_ok=True)
        os.makedirs(model_dir, exist_ok=True)

        # Obstacle in model
        with open(os.path.join(model_dir, "Obstacle.java"), "w") as f:
            f.write("package model;\npublic class Obstacle {}\n")

        # GamePanel in ui uses Obstacle via wildcard
        with open(os.path.join(ui_dir, "GamePanel.java"), "w") as f:
            f.write("package ui;\nimport model.*;\npublic class GamePanel {\n    private Obstacle obs;\n}\n")

        files = [
            MockFile("src/model/Obstacle.java", "Java", 5, 1),
            MockFile("src/ui/GamePanel.java", "Java", 5, 2),
        ]

        modules = ModuleDetector.detect_modules(files, tmpdir)
        rels, cycles, metrics = DependencyAnalyzer.analyze_dependencies(files, tmpdir, modules)

        # ui should depend on model
        ui_to_model = [r for r in rels if "ui" in r.source_key and "model" in r.target_key]
        assert len(ui_to_model) >= 1
