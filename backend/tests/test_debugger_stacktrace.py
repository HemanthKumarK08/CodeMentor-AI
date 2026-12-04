import os
import tempfile
import pytest
from app.debugger.stacktrace_parser import StackTraceParser
from app.debugger.root_cause_analyzer import RootCauseAnalyzer


def test_java_stacktrace_parsing():
    raw_trace = """Exception in thread "main" java.lang.NullPointerException: Cannot invoke "Car.update()" because "playerCar" is null
\tat ui.GamePanel.updateGame(GamePanel.java:145)
\tat ui.GamePanel.onTick(GamePanel.java:82)
\tat javax.swing.Timer.fireActionPerformed(Timer.java:313)
\tat java.desktop/java.awt.EventDispatchThread.run(EventDispatchThread.java:90)
"""
    result = StackTraceParser.parse(raw_trace)
    assert result["language"] == "java"
    assert "NullPointerException" in result["error_type"]
    assert len(result["frames"]) >= 2

    top = result["frames"][0]
    assert top["class_name"] == "GamePanel"
    assert top["method_name"] == "updateGame"
    assert top["line_number"] == 145
    assert top["is_internal"] is True

    external = [f for f in result["frames"] if not f.get("is_internal")][0]
    assert "javax.swing" in external.get("full_class_name", "")
    assert external["is_internal"] is False


def test_python_stacktrace_parsing():
    raw_trace = """Traceback (most recent call last):
  File "app/main.py", line 45, in handle_request
    response = service.process_data(data)
  File "app/service.py", line 12, in process_data
    return data["user"]["id"]
KeyError: 'user'
"""
    result = StackTraceParser.parse(raw_trace)
    assert result["language"] == "python"
    assert result["error_type"] == "KeyError"
    assert len(result["frames"]) == 2
    assert result["frames"][1]["file_path"] == "app/service.py"
    assert result["frames"][1]["line_number"] == 12


def test_root_cause_analyzer_with_fixture_files():
    with tempfile.TemporaryDirectory() as tmp_dir:
        # Create a mock java file
        src_dir = os.path.join(tmp_dir, "ui")
        os.makedirs(src_dir, exist_ok=True)
        game_panel_file = os.path.join(src_dir, "GamePanel.java")
        with open(game_panel_file, "w") as f:
            for i in range(1, 160):
                if i == 145:
                    f.write("        playerCar.update(ROAD_LEFT, ROAD_RIGHT);\n")
                else:
                    f.write(f"        // line {i}\n")

        raw_trace = """java.lang.NullPointerException: playerCar is null
\tat ui.GamePanel.updateGame(GamePanel.java:145)
"""
        parsed = StackTraceParser.parse(raw_trace)
        analysis = RootCauseAnalyzer.analyze(parsed, tmp_dir)

        assert analysis["error_type"] == "java.lang.NullPointerException"
        assert analysis["primary_frame"] is not None
        assert analysis["primary_frame"]["file_path"] == "ui/GamePanel.java"
        assert "playerCar.update" in (analysis["primary_frame"]["source_snippet"] or "")
        assert "GamePanel.java" in analysis["root_cause_summary"]
