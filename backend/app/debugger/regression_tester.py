import os
import re
import shlex
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple


class CommandSecurityViolationError(Exception):
    pass


class SandboxUnavailableError(Exception):
    pass


class RegressionTester:
    """Discovers repository test suites and provides safe, sandboxed execution or safe-disabled fallback."""

    # Whitelist of allowed executable commands for test runs
    ALLOWED_COMMAND_PREFIXES = [
        ["pytest"],
        ["python", "-m", "pytest"],
        ["python3", "-m", "pytest"],
        ["python", "-m", "unittest"],
        ["python3", "-m", "unittest"],
        ["mvn", "test"],
        ["gradle", "test"],
        ["./gradlew", "test"],
        ["gradlew", "test"],
        ["npm", "test"],
        ["npm", "run", "test"],
        ["npx", "jest"],
        ["npx", "vitest", "run"],
        ["npx", "vitest"],
    ]

    DISALLOWED_CHARS = re.compile(r"[;&|`$><\\!]")

    @classmethod
    def check_sandbox_runtime(cls) -> Tuple[bool, str, str]:
        """Verify whether an approved, isolated container runtime (Docker) is available and functional.
        
        Returns:
            Tuple[bool, str, str]: (is_available, runtime_type, details)
        """
        docker_path = shutil.which("docker")
        if not docker_path:
            return (
                False,
                "none",
                "Automated test execution is disabled: Docker runtime was not found on this host system. "
                "Direct host execution is prohibited to prevent untrusted code execution."
            )

        try:
            # Check daemon responsiveness with tight timeout
            res = subprocess.run(
                [docker_path, "info"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if res.returncode == 0:
                return True, "docker", "Docker container runtime is active and responsive."
            else:
                return (
                    False,
                    "none",
                    f"Docker binary found but daemon is not responsive (exit {res.returncode}): {res.stderr.strip()[:120]}"
                )
        except (subprocess.TimeoutExpired, Exception) as e:
            return False, "none", f"Docker availability probe failed: {str(e)}"

    @classmethod
    def discover_tests(cls, project_root: str) -> List[Dict[str, Any]]:
        """Scan repository structure to detect available testing frameworks and commands."""
        discovered = []

        if not os.path.exists(project_root):
            return discovered

        # 1. Check Python test suites
        py_tests_found = False
        for root, dirs, files in os.walk(project_root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "venv", "__pycache__", "build", "dist", ".backups")]
            for f in files:
                if (f.startswith("test_") and f.endswith(".py")) or f.endswith("_test.py"):
                    py_tests_found = True
                    break
            if py_tests_found:
                break

        if py_tests_found or any(os.path.exists(os.path.join(project_root, f)) for f in ["pytest.ini", "tox.ini", "pyproject.toml"]):
            discovered.append({
                "framework": "pytest",
                "language": "python",
                "recommended_command": "pytest",
                "description": "Python pytest test discovery",
            })

        # 2. Check Java test suites
        has_pom = os.path.exists(os.path.join(project_root, "pom.xml"))
        has_gradle = os.path.exists(os.path.join(project_root, "build.gradle")) or os.path.exists(os.path.join(project_root, "build.gradle.kts"))
        has_test_dir = os.path.exists(os.path.join(project_root, "src", "test"))

        if has_pom:
            discovered.append({
                "framework": "maven",
                "language": "java",
                "recommended_command": "mvn test",
                "description": "Maven test lifecycle",
            })
        elif has_gradle:
            discovered.append({
                "framework": "gradle",
                "language": "java",
                "recommended_command": "gradle test",
                "description": "Gradle test lifecycle",
            })
        elif has_test_dir:
            discovered.append({
                "framework": "junit",
                "language": "java",
                "recommended_command": "mvn test",
                "description": "Java test suite in src/test",
            })

        # 3. Check Node/JS test suites
        pkg_json_path = os.path.join(project_root, "package.json")
        if os.path.exists(pkg_json_path):
            discovered.append({
                "framework": "npm",
                "language": "javascript",
                "recommended_command": "npm test",
                "description": "Node.js npm test runner",
            })

        return discovered

    @classmethod
    def validate_command(cls, command_str: str) -> List[str]:
        """Validate that the test command is strictly safe, whitelisted, and free of injection operators."""
        if not command_str or not command_str.strip():
            raise CommandSecurityViolationError("Test command cannot be empty.")

        # Check for disallowed shell operators
        if cls.DISALLOWED_CHARS.search(command_str):
            raise CommandSecurityViolationError("Command contains disallowed shell metacharacters or operator chains.")

        try:
            tokens = shlex.split(command_str)
        except Exception as e:
            raise CommandSecurityViolationError(f"Command parsing failed: {e}")

        if not tokens:
            raise CommandSecurityViolationError("Empty command tokens.")

        # Check against allowed prefixes
        matches_whitelist = False
        for prefix in cls.ALLOWED_COMMAND_PREFIXES:
            if len(tokens) >= len(prefix) and tokens[:len(prefix)] == prefix:
                matches_whitelist = True
                break

        if not matches_whitelist:
            allowed_examples = [ " ".join(p) for p in cls.ALLOWED_COMMAND_PREFIXES ]
            raise CommandSecurityViolationError(
                f"Command `{command_str}` is not in the approved test runners whitelist: {allowed_examples}"
            )

        return tokens

    @classmethod
    def preview_test_execution(cls, project_root: str) -> Dict[str, Any]:
        """Generate comprehensive execution preview including sandbox status and manual fallback instructions."""
        discovered = cls.discover_tests(project_root)
        proposed_cmd = discovered[0]["recommended_command"] if discovered else "pytest"
        is_sandbox, sandbox_type, reason = cls.check_sandbox_runtime()

        manual_instructions = (
            f"Automated server-side execution is disabled because a secure isolated container sandbox (Docker) "
            f"is unavailable on this host. To run these tests safely, execute the following command manually in your local terminal "
            f"inside the project directory:\n\n    cd {project_root} && {proposed_cmd}"
        )

        return {
            "discovered_tests": [d["recommended_command"] for d in discovered],
            "proposed_command": proposed_cmd,
            "working_dir": project_root,
            "requires_approval": True,
            "sandbox_available": is_sandbox,
            "sandbox_type": sandbox_type,
            "runtime_disabled_reason": None if is_sandbox else reason,
            "manual_execution_instructions": manual_instructions,
            "network_policy": "DISABLED (offline)",
            "filesystem_policy": "READ_ONLY (/tmp separate tmpfs)",
            "timeout_seconds": 15,
            "memory_limit": "512MB",
            "side_effects_warning": (
                "Tests execute in a restricted non-root container with read-only repository mount and no network access."
                if is_sandbox
                else "Automated server-side execution is safely disabled on this host. Direct host execution is blocked."
            ),
        }

    @classmethod
    def execute_test(
        cls,
        project_root: str,
        command_str: str,
        approved: bool,
        timeout_seconds: int = 15,
    ) -> Dict[str, Any]:
        """Execute regression tests safely.
        
        If a container sandbox (Docker) is unavailable:
          - Automatically transitions to Safe-Disabled Mode.
          - Returns status 'EXECUTION_DISABLED'.
          - DOES NOT fall back to direct host subprocess execution.
          - Provides exact manual execution command.
        
        If a container sandbox is available:
          - Runs inside an isolated, non-root, read-only container with resource limits.
        """
        if not approved:
            return {
                "command": command_str,
                "status": "REJECTED",
                "sandbox_available": False,
                "sandbox_type": "none",
                "output": "",
                "error_output": "Test execution rejected: User approval is required.",
                "duration_seconds": 0.0,
                "manual_command": command_str,
            }

        # 1. Validate command syntax & whitelist
        tokens = cls.validate_command(command_str)
        abs_root = os.path.abspath(project_root)
        if not os.path.isdir(abs_root):
            raise FileNotFoundError(f"Project directory not found: {project_root}")

        # 2. Check Sandbox Availability
        is_sandbox, sandbox_type, reason = cls.check_sandbox_runtime()

        if not is_sandbox:
            # Safe-Disabled Mode: Refuse host execution, return instructions
            return {
                "command": command_str,
                "status": "EXECUTION_DISABLED",
                "sandbox_available": False,
                "sandbox_type": "none",
                "output": "",
                "error_output": (
                    f"Automated test execution is safely disabled on this system:\n"
                    f"{reason}\n\n"
                    f"Direct execution on the host machine is strictly blocked to prevent untrusted repository code "
                    f"from compromising your system. SECURITY WARNING: Do NOT execute untrusted repository test scripts "
                    f"directly on your host OS. Always run inside an isolated ephemeral container (Docker/Podman) or disposable VM.\n"
                    f"Manual command (inside sandbox):\n"
                    f"    cd {abs_root} && {command_str}"
                ),
                "duration_seconds": 0.0,
                "manual_command": f"cd {abs_root} && {command_str}",
            }

        # 3. Secure Containerized Execution (when Docker is present)
        # Runtime image selection by language
        runtime_image = "python:3.11-slim"
        if tokens[0] in ("mvn", "gradle"):
            runtime_image = "maven:3.9-eclipse-temurin-17"
        elif tokens[0] == "npm":
            runtime_image = "node:20-slim"

        container_cmd = [
            "docker", "run", "--rm",
            "--network", "none",
            "--read-only",
            "-v", f"{abs_root}:/workspace:ro",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
            "-w", "/workspace",
            "--user", "1000:1000",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--memory", "512m",
            "--cpus", "1.0",
            "--pids-limit", "64",
            runtime_image,
        ] + tokens

        start_time = time.time()
        try:
            proc = subprocess.run(
                container_cmd,
                capture_output=True,
                text=True,
                timeout=max(1, min(timeout_seconds, 30)),
            )
            duration = round(time.time() - start_time, 2)
            status = "PASSED" if proc.returncode == 0 else "FAILED"
            return {
                "command": command_str,
                "status": status,
                "sandbox_available": True,
                "sandbox_type": "docker",
                "return_code": proc.returncode,
                "output": proc.stdout[-10000:],
                "error_output": proc.stderr[-10000:],
                "duration_seconds": duration,
                "manual_command": command_str,
            }
        except subprocess.TimeoutExpired:
            duration = round(time.time() - start_time, 2)
            return {
                "command": command_str,
                "status": "TIMED_OUT",
                "sandbox_available": True,
                "sandbox_type": "docker",
                "return_code": -1,
                "output": "",
                "error_output": f"Sandboxed test run timed out after {timeout_seconds} seconds.",
                "duration_seconds": duration,
                "manual_command": command_str,
            }
        except Exception as e:
            duration = round(time.time() - start_time, 2)
            return {
                "command": command_str,
                "status": "ERROR",
                "sandbox_available": True,
                "sandbox_type": "docker",
                "return_code": -1,
                "output": "",
                "error_output": f"Container execution error: {str(e)}",
                "duration_seconds": duration,
                "manual_command": command_str,
            }
