# Spend Ops Control Tower

**A Product Operations case study: can an AI model categorize messy company expenses better than fixed rules, and is it good enough to trust?**

> Personal project by Alex Meisel. All data is **synthetic**. No employer data and no employer claims.

## Result: a real AI model vs. fixed rules

The question: on messy expenses, does an AI model categorize better than hand-written rules?

| 240 final-test expenses | Fixed rules (version 1) | AI model (Qwen 3.5 4B) |
|---|---|---|
| Correct, of the 204 that fit a category | 65 (32%) | **168 (82%)** |
| 95% range | 26% to 39% | 77% to 87% |
| Unclear expenses sent to a person, of 36 | 0 | 22 |
| Time per expense | under 1 ms | 24 seconds on a 2014 desktop processor |

The AI alone was right on 108 expenses and the rules alone on 5 (exact paired test, p < 0.0001). Full output: [eval/messy/final.json](eval/messy/final.json).

**What the practice run changed.** On 60 separate practice expenses, the first prompt scored 35 of 49 but never once said it was unsure. Giving the model the same "No good fit" and "Can't tell" answers the human labeler had raised that to 39 of 49, and it began sending unclear expenses to a person. The prompt, settings and labels were then frozen before the final test.

**Conclusion: use it to suggest, not to approve.** It handled 206 of 240 expenses without asking, and 38 of those were wrong. That is a good first draft for a person to confirm, and not good enough to run alone. Its misses also show a gap in the category list: nothing covers taxis, parking, fuel or car rental.

### How far to trust this

- **The expenses are made up.** Claude wrote all 300. This is not evidence about real company spending.
- **One person labeled them,** working from plain-English descriptions Claude wrote. The model saw only the raw card text. On 30 repeats, all 30 labels matched.
- **Some labels are debatable or look like slips,** such as a recruiter's placement fee marked as software. They were left alone after scoring, along with two pairs of similar expenses labeled differently.
- **The rules were not designed for text this messy,** so some AI advantage was expected.
- **A larger model was dropped.** Gemma 4 12B was planned as a second opinion but took about 10 minutes per expense on this computer.
- **Built with Claude as a coding assistant.**

Reproduce the score from the saved answers, with no model installed: `python -m spendops.messy_eval --split final`

## Version 1: rules-based case study

Version 1 uses no AI. Both router tiers are fixed rules, and its costs are assumed prices.

- **Data:** 10,000 generated records with planted problems, so the totals describe the generator and not a real company.
- **Found:** 2,715 records (27%) had a planted problem. Stuck approvals were the largest group (941). See [analysis/findings.md](analysis/findings.md).
- **Built:** policy checks for limits, receipts and duplicates run before approval. Any flagged record goes to a person and is never auto-approved. Tests enforce this.
- **Score:** 92.0% for the two-tier rules vs. 90.5% for one tier on 200 cases. That is three cases, which could be chance.
- **Known flaws:** easy records contain the answer's keywords, hard records have a randomly assigned category, and some duplicate invoices carry the wrong label. Those flaws are why the test above uses new data.
- **Dashboard:** [dashboard/index.html](dashboard/index.html)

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

## Run it locally (no API keys, stdlib only)

```bash
git clone https://github.com/phatcobra/spend-ops-control-tower
cd spend-ops-control-tower
python scripts/run_all.py        # generate -> analyze -> eval -> dashboard
python -m pytest                 # 42 tests (dev: pip install pytest)
python proof/check_deployment.py --local   # executes the Lambda handler in-process
```

Then open `dashboard/index.html`. Everything here runs offline and gives the same results every time.

## How the version 1 rules router decides

Routing signals are observable *before* classification: unknown/ambiguous vendor, generic description, amount > $5,000, or a procurement commitment → strong tier; everything else → cheap tier. On the gold set that split was **136 cheap / 64 strong**. Each decision logs tier, backend, modelled cost, measured latency and confidence ([spendops/router.py](spendops/router.py)).

## Run the AI model yourself

Install [Ollama](https://ollama.com), run `ollama pull qwen3.5:4b`, then `python -m spendops.messy_eval --split dev --live`. Saved answers are reused, so delete `eval/messy/responses.jsonl` first to make the model answer again. It runs on your own computer with no API key.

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
| `spendops/llm.py` / `messy_eval.py` | AI model connection, and the test against the rules |
| `data/messy/` | 300 messy expenses, hand labels, practice/final split |
| `template.yaml` | SAM template (Lambda, EventBridge, DynamoDB, CloudWatch) |
| `proof/check_deployment.py` | Local and live deployment proof |
| `tests/` | Generator determinism, policy, router, eval reproducibility |
