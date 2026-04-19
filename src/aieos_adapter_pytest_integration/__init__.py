"""AIEOS adapter: test.integration via pytest.

Differs from adapter-pytest-unit by accepting a dependency_fixtures
configuration input that is forwarded to pytest as environment variables.
The normalization pathway is otherwise identical.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__version__ = "1.0.0"


@dataclass
class AdapterResult:
    findings: dict[str, Any] | None
    evidence: list[str]
    exit_code: int


class PytestIntegrationAdapter:
    """Runs pytest with dependency-fixture hooks and returns canonical JUnit-JSON."""

    def __init__(self, python_executable: str | None = None) -> None:
        self._python = python_executable or sys.executable

    def execute(self, inputs: dict[str, Any]) -> AdapterResult:
        fixtures_dir = Path(inputs["fixtures_dir"]).resolve()
        if not fixtures_dir.is_dir():
            return AdapterResult(findings=None, evidence=["exit-code:2"], exit_code=2)

        # Dependency fixtures — a free-form object — are forwarded to pytest as
        # AIEOS_DEP_<KEY>=<VALUE> environment variables so tests can read them
        # without a pytest plugin. Nested objects are flattened with dots.
        dep_fixtures = inputs.get("dependency_fixtures") or {}
        env_additions = _flatten_dep_fixtures(dep_fixtures)

        with tempfile.TemporaryDirectory() as tmp:
            junit_path = Path(tmp) / "junit.xml"
            cmd = [
                self._python,
                "-m",
                "pytest",
                ".",
                "--rootdir=.",
                f"--junit-xml={junit_path}",
                "-o",
                "junit_suite_name=integration",
                "-q",
                "--no-header",
                "-p",
                "no:cacheprovider",
            ]
            proc = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                cwd=fixtures_dir,
                env={**os.environ, **env_additions},
            )
            if not junit_path.is_file():
                return AdapterResult(
                    findings=None,
                    evidence=[
                        f"exit-code:{proc.returncode}",
                        f"stderr:{proc.stderr[:200]}",
                    ],
                    exit_code=proc.returncode,
                )
            findings = junit_xml_to_canonical_json(junit_path.read_text())
            return AdapterResult(
                findings=findings,
                evidence=[
                    f"junit-report:{junit_path.name}",
                    f"dep-fixture-count:{len(dep_fixtures)}",
                    f"exit-code:{proc.returncode}",
                ],
                exit_code=0,
            )


def _flatten_dep_fixtures(obj: dict[str, Any], prefix: str = "AIEOS_DEP_") -> dict[str, str]:
    """Flatten a dict into env-var-shaped string keys/values."""
    flat: dict[str, str] = {}

    def walk(node: Any, key_parts: list[str]) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, [*key_parts, str(k)])
        elif isinstance(node, list):
            flat[prefix + "_".join(key_parts).upper()] = ",".join(map(str, node))
        else:
            flat[prefix + "_".join(key_parts).upper()] = str(node)

    walk(obj, [])
    return flat


def junit_xml_to_canonical_json(xml_text: str) -> dict[str, Any]:
    """Convert JUnit 4 XML to the canonical JSON representation."""
    root = ET.fromstring(xml_text)
    suites = root if root.tag == "testsuites" else ET.Element("testsuites", {})
    if root.tag == "testsuite":
        suites = ET.Element("testsuites", root.attrib)
        suites.append(root)

    total_tests = 0
    total_failures = 0
    total_errors = 0
    total_time = 0.0
    testsuites_json = []
    for ts in suites.findall("testsuite"):
        tests = int(ts.get("tests", 0))
        failures = int(ts.get("failures", 0))
        errors = int(ts.get("errors", 0))
        time = float(ts.get("time", 0.0) or 0.0)
        total_tests += tests
        total_failures += failures
        total_errors += errors
        total_time += time
        testcases_json = []
        for tc in ts.findall("testcase"):
            testcase = {"name": tc.get("name", ""), "classname": tc.get("classname", "")}
            if "time" in tc.attrib:
                testcase["time"] = float(tc.get("time", 0.0) or 0.0)
            fail_el = tc.find("failure")
            if fail_el is not None:
                testcase["failure"] = {
                    "message": fail_el.get("message", ""),
                    "type": fail_el.get("type", ""),
                    "text": (fail_el.text or "").strip(),
                }
            err_el = tc.find("error")
            if err_el is not None:
                testcase["error"] = {
                    "message": err_el.get("message", ""),
                    "type": err_el.get("type", ""),
                    "text": (err_el.text or "").strip(),
                }
            skip_el = tc.find("skipped")
            if skip_el is not None:
                testcase["skipped"] = {"message": skip_el.get("message", "")}
            testcases_json.append(testcase)
        testsuites_json.append(
            {
                "name": ts.get("name", ""),
                "tests": tests,
                "failures": failures,
                "errors": errors,
                "time": time,
                "testcase": testcases_json,
            }
        )

    return {
        "name": suites.get("name", "") or (testsuites_json[0]["name"] if testsuites_json else ""),
        "tests": total_tests,
        "failures": total_failures,
        "errors": total_errors,
        "time": total_time,
        "testsuite": testsuites_json,
    }
