# Contributing to Spend Ops Control Tower

This case study compares fixed rules and a local model on synthetic expenses. Start with a reproducible example. Please use invented vendors, invented amounts and synthetic records. Keep real statements, receipts, employer information and credentials out of issues, logs and commits.

## Set up a local copy

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). Fork the repository, clone your fork, then run these commands from its root.

```sh
git switch -c fix/short-description
uv sync --locked --extra dev --no-install-project
```

The project runs directly from the checkout. The locked environment contains the test, type checking and formatting tools. No cloud account or model download is needed for the checks below.

## Check your change

```sh
uv run --no-sync ruff format .
uv run --no-sync ruff check .
uv run --no-sync mypy spendops scripts proof
uv run --no-sync python -m pytest -q --cov=spendops --cov-branch --cov-report=term-missing --cov-fail-under=80
uv run --no-sync python proof/check_deployment.py --local
```

For reporting changes, run `python scripts/run_all.py` and open `dashboard/index.html`. Timings vary by machine. Review the diff and leave out unrelated timing changes. If you update development dependencies, regenerate `uv.lock` with `uv lock` and commit the manifest and lock together.

## Keep the benchmark comparable

- Keep the final split, saved model replies, category guide, frozen settings and labels intact. Use a new experiment folder for a different protocol.
- Run `python -m pytest tests/test_saved_evaluation.py` from the development environment to compare a replay with the published report.
- Keep true categories and labeling notes out of classifier inputs. Flagged records must still go to a person.
- Test each bug fix with a small example that fails before the fix and passes afterward.

## Submit a pull request

Describe the problem, the observed behavior and the expected outcome. Include the commands you ran, any metric changes and their denominators. Include a screenshot for a dashboard change. Explain any changes to the synthetic data or scoring method so a reviewer can distinguish a new experiment from a correction. Link the related issue if one exists.
