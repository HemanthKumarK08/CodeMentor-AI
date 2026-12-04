import os
import pytest
from app.debugger.static_analyzer import StaticAnalyzer


def test_java_try_with_resources_does_not_trigger_false_positive(tmp_path):
    # This pattern exists in ScoreManager.java and previously caused 3 false positives
    score_mgr = tmp_path / "ScoreManager.java"
    score_mgr.write_text(
        "import java.io.*;\n"
        "public class ScoreManager {\n"
        "    public void loadScores() {\n"
        "        try (BufferedReader reader = new BufferedReader(new FileReader(\"scores.dat\"))) {\n"
        "            String line = reader.readLine();\n"
        "        } catch (IOException e) {\n"
        "            e.printStackTrace();\n"
        "        }\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )

    issues = StaticAnalyzer.analyze_project(str(tmp_path))
    resource_leaks = [i for i in issues if i["issue_type"] == "resource_leak"]
    assert len(resource_leaks) == 0, f"Expected 0 resource leak issues for try-with-resources, found: {resource_leaks}"


def test_java_unclosed_resource_is_detected(tmp_path):
    bad_code = tmp_path / "BadResource.java"
    bad_code.write_text(
        "import java.io.*;\n"
        "public class BadResource {\n"
        "    public void readUnsafe() throws Exception {\n"
        "        FileInputStream fis = new FileInputStream(\"file.txt\");\n"
        "        fis.read();\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )

    issues = StaticAnalyzer.analyze_project(str(tmp_path))
    resource_leaks = [i for i in issues if i["issue_type"] == "resource_leak"]
    assert len(resource_leaks) == 1
    assert resource_leaks[0]["severity"] in ("CRITICAL", "HIGH")
    assert resource_leaks[0]["evidence"]["finding_kind"] == "HEURISTIC_WARNING"


def test_js_loose_equality_null_check_idiom_not_flagged(tmp_path):
    js_code = tmp_path / "util.js"
    js_code.write_text(
        "function check(val) {\n"
        "    if (val == null) {\n"
        "        return true;\n"
        "    }\n"
        "    return false;\n"
        "}\n",
        encoding="utf-8",
    )

    issues = StaticAnalyzer.analyze_project(str(tmp_path))
    loose_eq = [i for i in issues if "Loose equality" in i["title"]]
    assert len(loose_eq) == 0, f"Expected 0 loose equality issues for `== null`, found: {loose_eq}"


def test_js_loose_equality_generic_is_flagged_as_heuristic_warning(tmp_path):
    js_code = tmp_path / "bad_eq.js"
    js_code.write_text(
        "function compare(a, b) {\n"
        "    if (a == b) {\n"
        "        return true;\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )

    issues = StaticAnalyzer.analyze_project(str(tmp_path))
    loose_eq = [i for i in issues if "Loose equality" in i["title"]]
    assert len(loose_eq) == 1
    assert loose_eq[0]["evidence"]["finding_kind"] == "HEURISTIC_WARNING"


def test_deduplication_of_static_analyzer_findings(tmp_path):
    py_code = tmp_path / "bad.py"
    # Even if multiple regex patterns or rule passes hit the same line, duplicate should be suppressed
    py_code.write_text(
        "def run():\n"
        "    open('test.txt', 'r').read()\n",
        encoding="utf-8",
    )

    issues = StaticAnalyzer.analyze_project(str(tmp_path))
    line_types = [(i["file_path"], i["start_line"], i["issue_type"]) for i in issues]
    assert len(line_types) == len(set(line_types)), "Duplicate issues were detected for the same file/line/type."
