"""Unit tests for adapter-pytest-integration."""

from __future__ import annotations

from pathlib import Path

from aieos_adapter_pytest_integration import (
    PytestIntegrationAdapter,
    _flatten_dep_fixtures,
    junit_xml_to_canonical_json,
)


def test_valid_input_produces_canonical_findings(tmp_path: Path):
    fixture = tmp_path / "fixtures"
    fixture.mkdir()
    (fixture / "test_smoke.py").write_text("def test_one():\n    assert 1 == 1\n")

    result = PytestIntegrationAdapter().execute({"fixtures_dir": str(fixture)})

    assert result.exit_code == 0
    assert result.findings is not None
    assert result.findings["tests"] == 1
    assert result.findings["failures"] == 0
    assert result.findings["testsuite"][0]["name"] == "integration"


def test_dependency_fixtures_forwarded_as_env_vars(tmp_path: Path):
    fixture = tmp_path / "fixtures"
    fixture.mkdir()
    (fixture / "test_env.py").write_text(
        "import os\n"
        "def test_env_var_present():\n"
        "    assert os.environ.get('AIEOS_DEP_DB_URL') == 'postgres://localhost/test'\n"
    )

    result = PytestIntegrationAdapter().execute(
        {
            "fixtures_dir": str(fixture),
            "dependency_fixtures": {"db": {"url": "postgres://localhost/test"}},
        }
    )

    assert result.exit_code == 0
    assert result.findings["tests"] == 1
    assert result.findings["failures"] == 0


def test_error_input_returns_structured_error(tmp_path: Path):
    result = PytestIntegrationAdapter().execute({"fixtures_dir": str(tmp_path / "nope")})

    assert result.findings is None
    assert result.exit_code != 0


def test_flatten_dep_fixtures_handles_nesting_and_lists():
    flat = _flatten_dep_fixtures({"db": {"url": "x", "port": 5432}, "targets": ["alpha", "beta"]})

    assert flat == {
        "AIEOS_DEP_DB_URL": "x",
        "AIEOS_DEP_DB_PORT": "5432",
        "AIEOS_DEP_TARGETS": "alpha,beta",
    }


def test_xml_normalizer_handles_failure_and_skipped():
    xml = """<?xml version="1.0"?>
<testsuites name="integration">
  <testsuite name="integration" tests="2" failures="1" errors="0" time="0.05">
    <testcase name="test_ok" classname="integration"/>
    <testcase name="test_fails" classname="integration">
      <failure message="nope" type="AssertionError">assert False</failure>
    </testcase>
  </testsuite>
</testsuites>"""

    findings = junit_xml_to_canonical_json(xml)

    assert findings["tests"] == 2
    assert findings["failures"] == 1
    assert findings["testsuite"][0]["testcase"][1]["failure"]["message"] == "nope"
