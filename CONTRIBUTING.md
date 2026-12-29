# Contributing to Spend Ops Control Tower

This case study compares fixed rules and a local model on synthetic expenses. Start with a reproducible example. Please use invented vendors, invented amounts and synthetic records. Keep real statements, receipts, employer information and credentials out of issues, logs and commits.

## Setup

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). CI uses the version in [.python-version](.python-version) and uv 0.12.10. Fork the repository, replace YOUR-HANDLE with your GitHub username and run the following commands.

```sh
git clone https://github.com/YOUR-HANDLE/spend-ops-control-tower.git
cd spend-ops-control-tower
git switch -c fix/short-description
uv sync --locked --extra dev --no-install-project
```

The project runs directly from the checkout. The locked environment contains the test, type checking and formatting tools. No cloud account or model download is needed for the checks below.

Leave `TABLE_NAME` unset for local checks. The [.env.example](.env.example) file documents optional settings. The application reads environment variables directly. Use the development split for experiments. Keep a clean copy of the frozen responses so that you can repeat the original comparison.

## Code style and linting

Follow the existing separation between categorization and approval. For example, a confident category prediction must still pass receipt and amount checks. Keep policy decisions in `spendops/policy.py` and routing in `spendops/router.py`. Run the same checks as CI from the repository root.

```sh
uv run --no-sync ruff format --check .
uv run --no-sync ruff check .
uv run --no-sync mypy spendops scripts proof
```

Use `uv run --no-sync ruff format .` to apply formatting, then review the diff before submitting.

## Testing

Add a focused regression test in `tests/`. For example, a change to a spending limit should cover purchases immediately below, at and above the limit. Check both the resulting flag and the action a reviewer would see. CI requires at least 80% coverage with branch measurement enabled.

```sh
uv run --no-sync python -m pytest -q --cov=spendops --cov-branch --cov-report=term-missing --cov-fail-under=80
uv run --no-sync python proof/check_deployment.py --local
```

The local proof should send one flagged invoice to review and mark a clean purchase as eligible for automatic approval. A failure here means the handler's public response needs investigation even if an individual rule passed its unit test.

For reporting changes, run `python scripts/run_all.py` and open `dashboard/index.html`. Timings vary by machine. Review the diff and leave out unrelated timing changes. If you update development dependencies, regenerate `uv.lock` with `uv lock` and commit the manifest and lock together.

## Keep the benchmark comparable

- Keep the final split, saved model replies, category guide, frozen settings and labels intact. Use a new experiment folder for a different protocol.
- Run `uv run --no-sync python -m pytest tests/test_saved_evaluation.py` to compare a replay with the published report. It checks 204 clear labels and 36 uncertain cases separately. Keep these results separate from the 200-case rules dashboard.
- Keep true categories and labeling notes out of classifier inputs. Flagged records must still go to a person.
- Test each bug fix with a small example that fails before the fix and passes afterward.

## Submit a pull request

Follow the [code of conduct](CODE_OF_CONDUCT.md) when discussing results. Use the [security policy](SECURITY.md) for sensitive reports.

Describe the problem, the observed behavior and the expected outcome. Include the commands you ran, any metric changes and their denominators. Include a screenshot for a dashboard change. Explain any changes to the synthetic data or scoring method so a reviewer can distinguish a new experiment from a correction. Link the related issue if one exists.
