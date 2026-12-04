import os
import json
import logging
from typing import Dict, Any, List

from app.test_generation.test_generation_schemas import FrameworkDetectResponse

logger = logging.getLogger("codementor.test_generation.detector")


class TestFrameworkDetector:
    """Detects repository test frameworks and test library configurations."""

    @classmethod
    def detect(cls, project_root: str) -> FrameworkDetectResponse:
        """Inspects root manifests to identify the idiomatic test runner and library conventions."""
        abs_root = os.path.abspath(project_root)

        # 1. Check Java (Maven or Gradle)
        pom_path = os.path.join(abs_root, "pom.xml")
        gradle_path = os.path.join(abs_root, "build.gradle")
        gradle_kts_path = os.path.join(abs_root, "build.gradle.kts")

        if os.path.exists(pom_path):
            test_libs: List[str] = []
            try:
                with open(pom_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read().lower()
                    if "junit-jupiter" in content or "org.junit.jupiter" in content:
                        test_libs.append("JUnit 5 (Jupiter)")
                    if "mockito" in content:
                        test_libs.append("Mockito")
                    if "assertj" in content:
                        test_libs.append("AssertJ")
            except Exception:
                pass

            framework = "junit5" if any("jupiter" in l.lower() for l in test_libs) else "junit5"
            return FrameworkDetectResponse(
                detected_framework=framework,
                language="java",
                build_tool="maven",
                manifest_path="pom.xml",
                recommended_command="mvn test",
                installed_test_libraries=test_libs or ["JUnit 5"],
            )

        if os.path.exists(gradle_path) or os.path.exists(gradle_kts_path):
            manifest = "build.gradle" if os.path.exists(gradle_path) else "build.gradle.kts"
            return FrameworkDetectResponse(
                detected_framework="junit5",
                language="java",
                build_tool="gradle",
                manifest_path=manifest,
                recommended_command="gradle test",
                installed_test_libraries=["JUnit 5"],
            )

        # 2. Check JavaScript / TypeScript (package.json)
        pkg_path = os.path.join(abs_root, "package.json")
        if os.path.exists(pkg_path):
            test_libs = []
            detected = "vitest"
            try:
                with open(pkg_path, "r", encoding="utf-8", errors="replace") as f:
                    data = json.load(f)
                    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                    scripts = data.get("scripts", {})

                    if "vitest" in deps or "vitest" in scripts.get("test", ""):
                        detected = "vitest"
                        test_libs.append("Vitest")
                    elif "jest" in deps or "jest" in scripts.get("test", ""):
                        detected = "jest"
                        test_libs.append("Jest")
                    if "@testing-library/react" in deps:
                        test_libs.append("React Testing Library")
            except Exception:
                pass

            rec_cmd = "npx vitest run" if detected == "vitest" else "npm test"
            return FrameworkDetectResponse(
                detected_framework=detected,
                language="javascript",
                build_tool="npm",
                manifest_path="package.json",
                recommended_command=rec_cmd,
                installed_test_libraries=test_libs or [detected.capitalize()],
            )

        # 3. Check Python
        py_files = [f for f in ["pytest.ini", "pyproject.toml", "setup.py", "requirements.txt"] if os.path.exists(os.path.join(abs_root, f))]
        if py_files or any(f.endswith(".py") for f in os.listdir(abs_root) if os.path.isfile(os.path.join(abs_root, f))):
            manifest = py_files[0] if py_files else None
            return FrameworkDetectResponse(
                detected_framework="pytest",
                language="python",
                build_tool="pip",
                manifest_path=manifest,
                recommended_command="pytest",
                installed_test_libraries=["pytest"],
            )

        # Fallback default
        return FrameworkDetectResponse(
            detected_framework="pytest",
            language="generic",
            build_tool="unknown",
            manifest_path=None,
            recommended_command="pytest",
            installed_test_libraries=[],
        )
