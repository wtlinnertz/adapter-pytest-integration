# MAPPING — adapter-pytest-integration

Normalization decisions for the `test.integration` contract.

## Tool

pytest, same as adapter-pytest-unit. Invocation: `python -m pytest .
--rootdir=. --junit-xml=<tmp>` with `cwd=fixtures_dir` and
`-o junit_suite_name=integration` so the testsuite element is labeled
`integration` rather than `unit`.

## Dependency fixtures

The contract's `dependency_fixtures` input is a free-form object
describing containerized-dependency config or equivalent. The adapter
flattens it to `AIEOS_DEP_<KEY>=<value>` environment variables before
invoking pytest:

- `{"db": {"url": "postgres://…"}}` -> `AIEOS_DEP_DB_URL=postgres://…`
- `{"targets": ["alpha", "beta"]}` -> `AIEOS_DEP_TARGETS=alpha,beta`

Tests consume the env vars directly; no pytest plugin required. Richer
fixture lifecycle (docker-compose spin-up, teardown) is deferred to v1.1.

## Canonical JUnit JSON + Evidence

Same mapping as adapter-pytest-unit — JUnit XML -> canonical JSON shape
frozen at findings/schemas/junit-xml.schema.json. Evidence includes:

- `junit-report:<filename>`
- `dep-fixture-count:<N>` (observability hook)
- `exit-code:<N>`

## Exit code semantics

Same as adapter-pytest-unit: `exit_code=0` on well-formed JUnit output
(test outcomes live in findings); `exit_code=2` on tool-plumbing errors
(missing fixtures, pytest failed to produce XML).
