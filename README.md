# adapter-pytest-integration

AIEOS adapter satisfying the `test.integration` capability contract. Wraps
`pytest` as a subprocess for integration-style test suites that may depend
on containerized fixtures, environment variables, or other orchestrated
dependencies.

## Contract

Claims: `test.integration` at contract version 1.0.0.
Contract file: `aieos-governance-foundation/contracts/test.integration.contract.yaml`.

## Development

```bash
pip install -e '.[dev]'
pytest
ruff check .
```

## Conformance

```bash
python -c "
from pathlib import Path
from conformance.harness.runner import load_suite, run_conformance
from aieos_adapter_pytest_integration import PytestIntegrationAdapter

suite = load_suite(Path('aieos-governance-foundation/conformance/test.integration-suite'))
result = run_conformance(
    suite=suite,
    adapter=PytestIntegrationAdapter(),
    adapter_id='adapter-pytest-integration',
    adapter_version='1.0.0',
    signing_identity='<ci-workflow-identity>',
)
print('PASS' if result.passed else 'FAIL', result.attestation or result.diagnostic)
"
```

## License

MIT. See `LICENSE`.
