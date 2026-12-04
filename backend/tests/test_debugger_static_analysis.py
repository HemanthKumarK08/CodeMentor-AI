import pytest
from app.debugger.static_analyzer import StaticAnalyzer
from app.debugger.severity_classifier import SeverityClassifier


def test_java_static_defect_detection():
    java_code = [
        "public class GameTest {\n",
        "    public void check(String s) {\n",
        '        if (s == "admin") {\n',  # String equality
        "            System.out.println(s);\n",
        "        }\n",
        "        try {\n",
        "            doWork();\n",
        "        } catch (Exception e) {}\n",  # Empty catch
        "    }\n",
        "}\n",
    ]
    issues = StaticAnalyzer._analyze_java(java_code, "GameTest.java")
    titles = [i.title for i in issues]

    assert any("String comparison" in t for t in titles)
    assert any("Empty catch block" in t for t in titles)


def test_python_static_defect_detection():
    py_code = [
        "def process(items=[]):\n",  # Mutable default
        "    try:\n",
        "        eval('2 + 2')\n",  # eval usage
        "    except:\n",  # Bare except
        "        pass\n",
    ]
    issues = StaticAnalyzer._analyze_python(py_code, "script.py")
    titles = [i.title for i in issues]

    assert any("Mutable default argument" in t for t in titles)
    assert any("Dynamic code execution" in t for t in titles)
    assert any("Bare" in t and "except" in t for t in titles)


def test_js_static_defect_detection():
    js_code = [
        "function validate(x) {\n",
        '    if (x == "123") {\n',  # Loose equality
        '        document.getElementById("app").innerHTML = x;\n',  # innerHTML XSS
        "    }\n",
        "}\n",
    ]
    issues = StaticAnalyzer._analyze_js_ts(js_code, "app.js")
    titles = [i.title for i in issues]

    assert any("Loose equality" in t for t in titles)
    assert any("innerHTML" in t for t in titles)


def test_sql_static_defect_detection():
    sql_code = [
        "DELETE FROM users;\n",  # Destructive unconditional DELETE
        "UPDATE accounts SET balance = 0;\n",  # Destructive unconditional UPDATE
        "SELECT * FROM users WHERE id = 1;\n",  # Safe query
    ]
    issues = StaticAnalyzer._analyze_sql(sql_code, "schema.sql")
    assert len(issues) >= 2
    for issue in issues:
        assert "Destructive SQL statement without WHERE clause" in issue.title


def test_severity_classifier():
    sev, conf = SeverityClassifier.classify_issue("sql_injection", "ast")
    assert sev == "CRITICAL"
    assert conf == 0.95

    sev, conf = SeverityClassifier.classify_issue("null_pointer_dereference", "ast")
    assert sev == "HIGH"
    assert conf == 0.90

    sev, conf = SeverityClassifier.classify_issue("string_equality", "ast")
    assert sev == "MEDIUM"

    sev, conf = SeverityClassifier.classify_issue("unknown_defect", "unknown")
    assert sev == "LOW"
