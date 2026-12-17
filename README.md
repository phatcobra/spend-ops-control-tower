# Spend Ops Control Tower

**A Product Operations case study, end to end: investigate the friction in a corporate spend operation, build an AI workflow that fixes the top problems, and prove — with evals — whether it actually works.**

> Personal project by Alex Meisel. All data is **synthetic** (generated in this repo, ground truth known by construction). No employer data, no employer claims — a self-taught builder demonstrating the work on a realistic problem in the finance-operations domain.

## 30-second summary

- **Investigated:** 10,000 synthetic spend records (card transactions, invoices, procurement requests; $18,566,688.18 over 90 days). Manual review baseline: **1,000 hours / $45,000 per quarter** at stated assumptions (6 min/record, $45/h loaded).
- **Found:** 2,715 records (27%) carried planted friction. Biggest cause: **stuck approvals — 941 records, ~897 extra hours** of follow-up, averaging 13.4 days in approval against a 5-day threshold. Plus 793 miscategorized records, 650 missing receipts, 494 over-policy-limit purchases, and 161 duplicate invoices. **$4,004,055.61** sat in over-limit + duplicate spend that should never clear as-is. Full report: [analysis/findings.md](analysis/findings.md).
- **Built:** an intake pipeline that categorizes each record, checks it against a policy book (per-category limits, receipt rules, duplicate detection) *before* approval, and routes work through a **model router** — cheap/fast tier for easy cases, strong tier for hard ones, with cost, latency and confidence logged per task. Anything flagged goes to a **human approval queue; flagged records are never auto-approved** (enforced in code, covered by tests).
- **Validated:** on a 200-case gold set, the router scores **92.0% categorization accuracy** and **0.917 policy-flag F1**, vs 90.5% / 0.852 for a cheap-only single-tier baseline — at **$0.00078/task, 61% cheaper than running everything on the strong tier** ($0.00200/task). Costs are modelled per-tier prices; latency is measured. Full numbers: [eval/results.json](eval/results.json).
- **Dashboard:** [dashboard/index.html](dashboard/index.html) — static, generated from the real findings + eval JSON.

## Architecture

```mermaid
flowchart LR
    A[Generator<br/>10k synthetic records<br/>+ ground truth] --> B[Investigation<br/>findings sized in $ and hours]
    B --> C[Intake pipeline]
    C --> D{Model router<br/>easy vs hard signals}
    D -->|easy| E[Cheap tier<br/>fast-rules-v1]
    D -->|hard| F[Strong tier<br/>deep-rules-v1]
    E --> G[Policy engine<br/>limits · receipts · duplicates]
    F --> G
    G -->|no flags| H[Auto-approve eligible]
    G -->|any flag| I[Human approval queue<br/>never auto-approved]
    A --> J[Eval harness<br/>200 gold cases]
    C --> J
    J --> K[Dashboard<br/>static HTML from real JSON]
    C --> L[Lambda + EventBridge<br/>DynamoDB evidence · CloudWatch]
```

## Run it locally (no API keys, stdlib only)

```bash
git clone https://github.com/phatcobra/spend-ops-control-tower
cd spend-ops-control-tower
python scripts/run_all.py        # generate -> analyze -> eval -> dashboard
python -m pytest                 # 17 tests (dev: pip install pytest)
python proof/check_deployment.py --local   # executes the Lambda handler in-process
```

Then open `dashboard/index.html`. Everything runs offline: the router's two tiers are deterministic local backends, so CI and any visitor get the same results.

## How the router decides

Routing signals are observable *before* classification: unknown/ambiguous vendor, generic description, amount > $5,000, or a procurement commitment → strong tier; everything else → cheap tier. On the gold set that split was **136 cheap / 64 strong**. Each decision logs tier, backend, modelled cost, measured latency and confidence ([spendops/router.py](spendops/router.py)).

## Plugging in an LLM backend

Backends are interchangeable behind one interface — `classify(record) -> (category, confidence)` plus `name` and `cost_per_task_usd`. `spendops/backends.py` ships the two local backends and an `LLMBackend` stub documenting the contract. The project is keyless by design; no provider is wired in.

## Deploy (AWS)

`template.yaml` is a SAM template mirroring [aws-operations-poc](https://github.com/phatcobra/aws-operations-poc): Lambda intake function, hourly EventBridge schedule, DynamoDB evidence table, CloudWatch dashboard + stale-heartbeat alarm, no IAM resources created (pre-provisioned runtime role passed as a parameter). `.github/workflows/deploy.yml` is a manual OIDC deploy in the same pattern as the POC.

**Deploy status — honest version:** the stack is deploy-ready but **not yet live**. Two blockers, both verified on 2026-12-17: (1) this VM's stored AWS credentials are rejected by STS (`InvalidClientTokenId`), so no direct deploy from here; (2) the POC's GitHub OIDC deploy role trust is scoped to `repo:phatcobra/aws-operations-poc` and must be extended to this repo before the deploy workflow can assume it. What *is* proven: the exact handler code passes the local proof (`proof/check_deployment.py --local` → PASS), and CI runs tests + the full pipeline + that proof on every push. `python proof/check_deployment.py --live` will verify the real function the moment a deploy lands.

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
| `template.yaml` | SAM template (Lambda, EventBridge, DynamoDB, CloudWatch) |
| `proof/check_deployment.py` | Local and live deployment proof |
| `tests/` | Generator determinism, policy, router, eval reproducibility |

## Method note

Baseline first, causes sized, then build, then measure the build against a baseline of its own. Every headline number above is regenerated by `scripts/run_all.py` — if a number in this README ever disagrees with the JSON outputs, the JSON is right and the README is stale.
