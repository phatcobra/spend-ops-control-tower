# Spend Ops Control Tower

[![CI](https://github.com/phatcobra/spend-ops-control-tower/actions/workflows/ci.yml/badge.svg)](https://github.com/phatcobra/spend-ops-control-tower/actions/workflows/ci.yml)

**Should a reviewer accept an AI-generated expense category automatically?** Keep a person in the loop. Qwen suggested 206 categories, and 38 were wrong or lacked a clear label.

A Product Operations case study by Alexander Meisel using 300 synthetic expenses and no employer or customer data.

## The study in 30 seconds

- **Design.** The first 60 practice cases guided prompt changes. Qwen 3.5 4B and fixed rules then took the same final test on the remaining **240 of 300** expenses.
- **Result.** Qwen matched 168 of 204 clear labels. The rules matched 65. Qwen sent 22 of 36 unclear expenses to a person and guessed a category on the remaining 14.
- **Reproduce it.** [Replay the 240-case test](#quick-start) from saved replies with Python alone or inspect the [final report](eval/messy/final.json).
- **Earlier study.** The [rules dashboard](https://phatcobra.github.io/spend-ops-control-tower/) compares one-tier and two-tier rules on **200 separate cases**. The Qwen results appear below.

![Qwen matched 82% of clear expense labels and fixed rules matched 32%. Qwen referred 22 of 36 unclear cases for review.](docs/expense-evaluation.svg)

[Read the labeling guide](docs/labeling/category-guide.md)

## Results on the final test

The model and rules saw the same 240 expenses. Accuracy uses the 204 with a clear label. The remaining 36 measure how often each method recognized that it needed help.

| 240 final-test expenses | Fixed rules (version 1) | AI model (Qwen 3.5 4B) |
|---|---|---|
| Correct, of the 204 that fit a category | 65 (32%) | **168 (82%)** |
| 95% Wilson interval | 26% to 39% | 77% to 87% |
| Unclear expenses sent to a person, of 36 | 0 | 22 |
| Time per expense | under 1 ms | 24 seconds on a 2014 desktop processor |

The AI alone was right on 108 expenses and the rules alone on 5 (exact paired test, p < 0.0001). The [saved responses](eval/messy/responses.jsonl) make the comparison reproducible offline.

**What the practice run changed.** On 60 separate practice expenses, the first prompt scored 35 of 49 but never once said it was unsure. Giving the model the same "No good fit" and "Can't tell" answers the human labeler had raised that to 39 of 49, and it began sending unclear expenses to a person. The prompt, settings and labels were then frozen before the final test.

**Why require a review?** Qwen returned 206 suggestions. Of those, 38 were wrong or lacked a clear label. Its errors also exposed a gap in the category list, which has no entry for taxis, parking, fuel or car rental.

### How far to trust this

- **The expenses are made up.** Claude wrote all 300. This is not evidence about real company spending.
- **One person labeled them** using plain-English descriptions Claude wrote. The model saw the transaction fields without the descriptions used for labeling. On 30 repeats, all 30 labels matched.
- **Some labels are debatable or look like slips,** such as a recruiter's placement fee marked as software. They were left alone after scoring, along with two pairs of similar expenses labeled differently.
- **The rules were not designed for text this messy,** so some AI advantage was expected.
- **A larger model was dropped.** Gemma 4 12B was planned as a second opinion but took about 10 minutes per expense on this computer.
- **AI assistance.** Claude helped generate the expenses and build the original project. Codex helped review the code, add tests and prepare the repository.

## Quick start

Use Python 3.12. The replay and the rules dashboard run offline with the Python standard library. No model, cloud account or API key is required.

```sh
git clone https://github.com/phatcobra/spend-ops-control-tower.git
cd spend-ops-control-tower
python -m spendops.messy_eval --split final
```

The replay should report **65/204** for rules and **168/204** for Qwen. It reads saved responses, checks the frozen prompt and labels, then writes the report to `eval/messy/final.json`. Rule execution times vary by machine.

To rebuild the separate rules dashboard, run `python scripts/run_all.py` and open `dashboard/index.html`. To check intake decisions locally, leave `TABLE_NAME` unset and run `python proof/check_deployment.py --local`. The [example environment file](.env.example) lists optional settings. The program reads the process environment directly.

## Tests and development

Read the [contribution guide](CONTRIBUTING.md), [code of conduct](CODE_OF_CONDUCT.md) and [security policy](SECURITY.md) before sharing reports or changes.

Install [uv](https://docs.astral.sh/uv/) and run the following commands from the repository root. The development tools are pinned in [uv.lock](uv.lock).

```sh
uv sync --locked --extra dev --no-install-project
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy spendops scripts proof
uv run --no-sync python -m pytest -q --cov=spendops --cov-branch --cov-report=term-missing --cov-fail-under=80
```

[GitHub Actions](.github/workflows/ci.yml) also checks the saved comparison, rebuilds the dashboard and runs the intake handler locally. Each successful run includes a downloadable XML coverage report. See the [contribution guide](CONTRIBUTING.md) for regression tests and benchmark conventions.

## Version 1 rules-based case study

The original workflow uses two tiers of fixed rules. Its cost assumptions are $0.0002 per first-tier case and $0.002 per second-tier case.

- **Data:** 10,000 generated records with planted problems, so the totals describe the generator and not a real company.
- **Found:** 2,715 records (27%) had a planted problem. Stuck approvals were the largest group (941). See [analysis/findings.md](analysis/findings.md).
- **Built:** policy checks for limits, receipts and duplicates run before approval. Any flagged record goes to a person and is never auto-approved. Tests enforce this.
- **Score:** 92.0% for the two-tier rules vs. 90.5% for one tier on 200 cases. That is three cases, which could be chance.
- **Known flaws:** easy records contain the answer's keywords, hard records have a randomly assigned category, and some duplicate invoices carry the wrong label. Those flaws are why the test above uses new data.
- [Open the 200-case rules dashboard](https://phatcobra.github.io/spend-ops-control-tower/) or inspect the [static HTML](dashboard/index.html).

**How to verify the sample.** The [expense simulation](spendops/generator.py) uses Python's
`random.Random` with two independent integer seeds. Seed 42 produces the 10,000 records
and labels. Seed 123 selects 200 matched pairs without replacement. [Regression tests](tests/test_generator.py)
check the full ordered data and the sample against SHA-256 digests recorded before the refactor.
The [report check](tests/test_router_eval.py) compares every published field except elapsed time.

The predictability flagged by Bandit B311 is deliberate in this simulation. Never use this
generator for secrets, real payment identifiers or security decisions.

```mermaid
flowchart LR
    A[Expense] --> B{Categorize}
    B -->|version 1| C[Fixed rules]
    B -->|tested above| D[AI model]
    D -->|no good answer| G[Person reviews]
    C --> E[Policy checks<br/>limits, receipts, duplicates]
    E -->|any flag| G
    E -->|no flags| F[Eligible for approval]
```

The AI model is tested on its own and is not yet connected to the policy checks.

## How the version 1 rules router decides

Routing signals are observable *before* classification: unknown/ambiguous vendor, generic description, amount > $5,000, or a procurement commitment → strong tier; everything else → cheap tier. On the gold set that split was **136 cheap / 64 strong**. Each decision logs tier, backend, modelled cost, measured latency and confidence ([spendops/router.py](spendops/router.py)).

## Optional live model run

Use only fictional inputs. If you set `SPENDOPS_OLLAMA_URL`, use HTTP with a port on `127.0.0.1`, `localhost` or `[::1]`. The client connects directly to loopback, refuses redirects and caps response sizes at 1 MiB. The offline replay skips the connection entirely.

To try the practice split from scratch, use a separate clone so the original responses remain intact. Install [Ollama](https://ollama.com), download the model with `ollama pull qwen3.5:4b` and start Ollama. In the separate clone, rename `eval/messy/responses.jsonl` to `responses.original.jsonl` in the same directory. Run `python -m spendops.messy_eval --split dev --live`. The program saves each response and reuses matching responses on later runs.

## Deployment status

The AWS SAM template defines a Lambda intake function, an EventBridge schedule, a DynamoDB evidence table and CloudWatch monitoring. CI exercises the handler locally. **No live AWS deployment has been verified.** The separate AWS workflow requires a manual launch on `main`, configured roles, an encryption key and private networking. See [deployment notes](docs/DEPLOY.md).

## Layout

| Path | What it is |
|---|---|
| `spendops/generator.py` | Seeded synthetic data + planted friction + ground truth |
| `spendops/analysis.py` | Investigation: findings report with stated assumptions |
| `spendops/router.py` / `backends.py` | Model router and its pluggable tiers |
| `spendops/policy.py` / `pipeline.py` | Policy checks; human-in-the-loop intake pipeline |
| `spendops/evaluate.py` | Gold-set eval: router vs single-tier baseline |
| `spendops/dashboard.py` | Static dashboard generator |
| `spendops/lambda_handler.py` | Lambda entry point (intake + scheduled evidence runs) |
| `spendops/llm.py` / `messy_eval.py` | AI model connection, and the test against the rules |
| `data/messy/` | 300 messy expenses, hand labels, practice/final split |
| `template.yaml` | SAM template (Lambda, EventBridge, DynamoDB, CloudWatch) |
| `proof/check_deployment.py` | Local and live deployment proof |
| `tests/` | Generator determinism, policy, router, eval reproducibility |

## License

Published for portfolio review. All rights reserved. See [LICENSE](LICENSE).
