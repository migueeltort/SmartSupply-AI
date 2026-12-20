# Automation

Keep future scripts thin. Delegate business logic to the installed package, document inputs and side effects and return a nonzero exit code on failure. Prefer the standard development commands in the root README while they suffice.

Run `scripts/ml-python -m pytest -q` or `scripts/ml-python -m smartsupply.forecasting ml --help` from the repository root. The launcher uses the activated environment or the project .venv, limits numerical libraries to one thread and records the local Git revision when available. Only Intel macOS needs the process-local loader path. See the [ML guide](../docs/machine-learning-forecasting.md#intel-macos-and-openmp).
