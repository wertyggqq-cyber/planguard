# Contributing

Thank you for considering a contribution to PlanGuard.

## Development setup

Clone the repository and install the development dependencies:

```bash
python -m pip install -e ".[test]"
```

Run the test suite:

```bash
python -m pytest -q
```

The CI workflow runs the test suite on Python 3.10–3.13 across Ubuntu, Windows, and macOS. It also builds the Python wheel and smoke-tests the Windows installer.

## Release process

Releases are published by pushing a Git tag that matches the version in `pyproject.toml` (for example, `v0.2.4`).

Before creating a release:

1. Update the version in `pyproject.toml`.
2. Update the version in `planguard/__init__.py` to the same value.
3. Run the test suite and verify the release changes.

Create and push the matching tag:

```bash
git tag v0.2.4
git push origin v0.2.4
```

GitHub Actions runs the tests, builds the Python wheel and Windows setup installer, then publishes a GitHub Release with these assets:

- `PlanGuard-Setup.exe`
- `planguard-package.zip`
- `install.ps1`
- `install.sh`

The Windows installer is built from a standalone executable that bundles Python and adds the installation directory to the current user's `PATH`.

## Notes

- Git is required for commands that inspect Git changes. The `verify -nogit` mode scans the current directory without invoking Git.
- Installer scripts in the repository are the source files used by the release workflow. End users should download published assets from [GitHub Releases](https://github.com/wertyggqq-cyber/planguard/releases).
