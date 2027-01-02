# Crash-recovery test matrix

`catalog.py` is the declarative disk-state oracle for 56 scenarios in groups
W, J, T, S, R, C, B, SN and persistent-block handling. The catalog tests run
as part of the ordinary pytest suite on the existing Windows/Linux/macOS CI
matrix.

## Scope

The current production branch does not yet contain the TransactionManager or
the crash adapter. The tests in this folder therefore validate the catalog,
its expected generation transitions, conflict handling and verifier contract.
They do **not** claim end-to-end product crash coverage.

The subprocess runner is ready for a real adapter and fails closed if the
adapter is missing. It never substitutes a mock transaction implementation.

## Adapter contract

Provide `planguard.testing.crash_adapter` with:

- `setup(fixture, workspace)`: create an actual fixture project, external
  protection store, key and authenticated starting state.
- `inject(fixture, workspace)`: call the real production service and reach
  exactly `fixture.fault_point`. The fault hook must terminate the child with
  `os._exit(86)`; ordinary exceptions are not accepted as crash injection.
- `inspect(fixture, workspace, phase=...)`: parse and authenticate actual
  disk state and return canonical keys used by `tests.crash.verify`.
- `recover(fixture, workspace)`: run the real recovery gate in the child and
  return a dict containing `status` equal to `ok`, `blocked` or `rejected`.

The verifier independently compares all catalog state fields and asserts M1,
M2 and L. The adapter may inspect storage layout but cannot override these
assertions.

## Run

```bash
python -m pytest -q tests/crash
python -m tests.crash.runner --validate-catalog
python -m tests.crash.runner --list
```

End-to-end runs will remain disabled until the production adapter exists. This
prevents a green CI result from falsely implying real crash-recovery coverage.
