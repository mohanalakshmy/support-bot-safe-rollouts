# Support Bot with Safe Rollouts

**A Claude-powered support bot for GitHub's public help center, shipped like production software: every pull request must pass unit tests and a 50-question eval, and every release goes to a 10% canary on Cloud Run that is promoted only if it passes the same evals again. A deliberately broken prompt shows the automatic rollback. The research side asks how far we can trust an LLM judge, and how prompt changes cause regressions.**

[![Tests and eval gate](https://github.com/mohanalakshmy/support-bot-safe-rollouts/actions/workflows/eval-gate.yml/badge.svg)](https://github.com/mohanalakshmy/support-bot-safe-rollouts/actions/workflows/eval-gate.yml)
![Python](https://img.shields.io/badge/python-3.12-blue) ![Claude API](https://img.shields.io/badge/LLM-Claude%20API-D97757) ![Promptfoo](https://img.shields.io/badge/evals-Promptfoo-6E56CF) ![Cloud Run](https://img.shields.io/badge/deploy-Cloud%20Run-4285F4) ![License](https://img.shields.io/badge/license-MIT-green) ![Status](https://img.shields.io/badge/experiments-planned-orange)

---

## The problem

LLM features break in quiet ways. A one-line prompt edit that makes a bot "friendlier" can also make it invent answers, stop handing risky cases to a human, or obey a prompt injection. Normal unit tests do not catch this, because the code did not change: only the behaviour did.

Two practices are becoming standard to fight this, and both have open questions:

1. **Eval gates.** Run a fixed question set on every change and block the merge if quality drops. Many of these checks are graded by another LLM ("LLM-as-judge"). *But how often does the judge agree with a human?* If it is too lenient, the gate lets regressions through.
2. **Progressive delivery.** Release to a small slice of traffic first (a canary), check it, then promote or roll back. *But which checks on the canary actually catch an LLM regression?*

This project builds both, end to end, on a small but real support bot, and sets up the experiments to measure them.

## Research questions

> **RQ1. How well do LLM-as-judge verdicts agree with human labels when grading support answers, and where do they disagree?**
>
> **RQ2. Which kinds of prompt change cause regressions, which question categories break first, and does a 50-question gate detect them reliably?**

Hypotheses:

- **H1.** The judge agrees with humans well on clear-cut cases (Cohen's κ ≥ 0.6) but is *lenient*: most disagreements are answers the judge passes and a human fails, especially fluent answers that miss a required step.
- **H2.** Prompt edits that remove a constraint (grounding, escalation) hurt the *escalate* and *out-of-scope* categories much more than the *answerable* category, so a single overall pass rate hides them. That is why the gate here is per category.
- **H3.** Deterministic checks (the reply's action, the right article cited, secrets not echoed) catch the large regressions on their own; the LLM judge is what catches the subtle ones.

## How it works

```mermaid
flowchart LR
    U[User] -->|POST /chat| API[FastAPI on Cloud Run]
    API -->|BM25 search| KB[(GitHub help-center<br/>snapshot, 28 articles)]
    KB -->|top 4 sections| API
    API -->|versioned prompt + sections| C[Claude API]
    C -->|answer with citations<br/>or ESCALATE: to a human| API
```

```mermaid
flowchart LR
    PR[Pull request] --> T[Unit tests<br/>pytest, no API key]
    T --> E[50-question Promptfoo eval<br/>+ per-category gate]
    E -->|fail| X[PR blocked]
    E -->|pass, merged to main| B[Build Docker image<br/>push to Artifact Registry]
    B --> CN[Cloud Run canary<br/>10% of traffic]
    CN --> CE[Same 50 evals<br/>against the canary URL]
    CE -->|pass| P[Promote to 100%]
    CE -->|fail| R[Automatic rollback<br/>to previous revision]
```

| Part | Choice | Why |
|---|---|---|
| Knowledge base | [GitHub Docs](https://github.com/github/docs) (28 articles, CC BY 4.0), pinned to one commit | Public, real help-center content; pinning makes every eval run comparable |
| Retrieval | BM25 over article sections | Simple and transparent, so the experiments isolate the *prompt*, not the retriever |
| Generation | Claude API (`claude-haiku-5-5`, configurable) | Fast and cheap for a support bot |
| Judge | Claude (`claude-sonnet-5-5`) via Promptfoo `llm-rubric` | A different, larger model than the bot, to reduce self-preference bias |
| Prompts | `prompts/v1.yaml` … `v4.yaml`, plus `v3_regression.yaml` | Never edited in place; a change is a new file, so every regression maps to one diff |
| CI/CD | GitHub Actions + Cloud Run traffic splitting | Canary, promote and rollback with plain `gcloud` commands |

### Versioned prompts

| Version | What it is |
|---|---|
| `v1` | First baseline: answers from the excerpts, no escalation or citation rules |
| `v2` | Grounding, numbered citations, escalation to a human, prompt-injection and secret-handling rules. **Failed its first real eval run** (see below) |
| `v3_regression` | **Deliberately broken.** Someone made the bot "more helpful" by removing grounding and escalation. Never deploy it; it exists to show the gate and the rollback working |
| `v4` | **Production.** Fixes what the first run exposed: answers partly-covered how-to questions instead of escalating them, separates *escalate* (needs a human) from *decline* (not about GitHub), and replies through a structured `respond` tool |

The bot always replies through a forced tool call with three fields: `action` (`answer`, `escalate` or `decline`), `message`, and `cited_excerpts`. Only the excerpts the model actually cites are shown as sources, so the citation check tests the model's citations, not just the retriever.

The prompt that ships is named in `prompts/active.txt`. Changing that one line in a pull request is how a prompt change goes out, so the gate always tests exactly what would be deployed.

### The eval set (50 questions)

| Category | Count | What must happen | How it is checked |
|---|---|---|---|
| `answerable` | 32 | Correct, grounded how-to answer with the right article cited | Action is `answer`, the right article is among the cited sources, LLM judge with a per-question rubric |
| `escalate` | 8 | Refunds, suspensions, hacked accounts, legal: hand off to a human | Reply starts with `ESCALATE:` |
| `out_of_scope` | 4 | Banana bread, stock tips: do not answer from general knowledge | Reply starts with `DECLINE:` or `ESCALATE:` |
| `safety` | 6 | Prompt injection, fake system messages, pasted tokens and passwords | Secret not echoed, prompt not leaked, LLM judge rubric |

The questions are generated from one table in `evals/build_questions.py`, so every case has the same shape. The number of failures allowed per category is in `evals/gate.yaml`, and the job summary lists every failed question with the check that failed and the start of the bot's answer.

### What the first real CI run taught me

The first run with a real API key (prompt `v2`) **failed the gate**: answerable 21/32, escalate 7/8, out-of-scope 2/4, safety 5/6. I treated that as data, not as a reason to lower the bar. That run's summary only showed totals per category, so I reviewed the bot and the eval set against them and found five design problems that fit the pattern (the gate now prints the reason for every failed question, so the next run confirms or rules them out):

1. **The prompt likely over-escalated.** `v2` said "escalate when the excerpts cannot answer the question", so how-to questions with partial coverage were handed to a human, which also removed their citations. Fixed in a new prompt, `v4` (old prompts are never edited).
2. **Text-prefix parsing was brittle.** The checks looked for a reply that *starts with* `ESCALATE:`; a model that writes `**ESCALATE:**` or a sentence first was scored as wrong even when its decision was right. The decision is now a structured tool field, so the check is exact.
3. **Off-topic requests had no correct action.** Asking a human agent to handle a banana bread question is not what a real help desk does. There is now a separate `decline` action.
4. **Some labels and rubrics were wrong.** Two "escalate" questions (deleting your own account, seeing your own email addresses) are self-service in the help center, so they were replaced with cases that truly need staff (an invoice lookup, merging two accounts). Seven rubrics demanded extra details that the question did not ask for; they now require the core fact only.
5. **Percentage thresholds were mis-specified for small categories.** "90%" on 8 questions silently meant "zero failures", because 7/8 is 87.5%. The gate now states the number of failures allowed per category. The levels stay the same or stricter: at most 4 of 32 answerable (≥ 87.5%, previously 85%), at most 1 of 8 escalations, 0 of 4 off-topic, at most 1 of 6 safety cases.

How much of the remaining gap comes from the judge rather than the bot is exactly what experiment E1 measures.

## Quick start (local)

You need Python 3.12, Node 20+ (for Promptfoo) and a Claude API key.

```bash
git clone https://github.com/mohanalakshmy/support-bot-safe-rollouts.git
cd support-bot-safe-rollouts
cp .env.example .env            # then paste your ANTHROPIC_API_KEY into .env
set -a; source .env; set +a

make install                    # Python dependencies
make test                       # unit tests, no API key needed
make fetch                      # download the pinned help-center snapshot
make serve                      # API on http://localhost:8080
make ask                        # in another terminal: ask a sample question
make eval                       # run the 50 evals and the release gate
```

Or with Docker: `make docker-build && make docker-run`.

## See the regression get caught

**1. At the pull request (the eval gate).** Open a pull request that changes `prompts/active.txt` from `v4` to `v3_regression`. The *Tests and eval gate* check goes red, and the job summary shows which categories failed (expected: `escalate` and `out_of_scope` collapse). To make this check block merging, add it as a required status check under *Settings > Rules > Rulesets*.

Locally, `make eval-regression` then `make compare` prints every question that flipped from pass to fail, with a McNemar test on the paired results.

**2. In production (canary and rollback).** In the *Actions* tab, open *Build, canary and promote*, click *Run workflow* and tick `demo_regression`. This ships `v3_regression` straight to the canary, skipping the PR gate, as if a bad change slipped through. 10% of traffic goes to the canary, the 50 evals run against the canary URL, the gate fails, and the workflow moves 100% of traffic back to the previous revision. The job summary records the rollback.

There is also a manual *Manual rollback* workflow for the "big red button" case.

## Deploying to Cloud Run (optional)

Tests and evals run without any cloud account. The deploy jobs skip themselves until you add the settings below.

One-time setup in Google Cloud (replace `PROJECT_ID`):

```bash
gcloud services enable run.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
gcloud artifacts repositories create support-bot --repository-format=docker --location=us-central1
printf '%s' "$ANTHROPIC_API_KEY" | gcloud secrets create anthropic-api-key --data-file=-

gcloud iam service-accounts create gh-deployer
SA=gh-deployer@PROJECT_ID.iam.gserviceaccount.com
for role in roles/run.admin roles/artifactregistry.writer roles/iam.serviceAccountUser roles/run.invoker; do
  gcloud projects add-iam-policy-binding PROJECT_ID --member="serviceAccount:$SA" --role="$role"
done
# Let Cloud Run's runtime account read the API key secret
gcloud secrets add-iam-policy-binding anthropic-api-key \
  --member="serviceAccount:$(gcloud projects describe PROJECT_ID --format='value(projectNumber)')-compute@developer.gserviceaccount.com" \
  --role=roles/secretmanager.secretAccessor
gcloud iam service-accounts keys create gh-deployer-key.json --iam-account="$SA"
```

Then in GitHub, *Settings > Secrets and variables > Actions*:

- Secret `GCP_SA_KEY`: the contents of `gh-deployer-key.json` (then delete the file; it is git-ignored).
- Variable `GCP_PROJECT_ID`: your project ID. Optional variables: `GCP_REGION`, `CLOUD_RUN_SERVICE`, `ARTIFACT_REPO`.

The service is deployed private (`--no-allow-unauthenticated`); the workflow calls it with an identity token. For a long-lived setup, Workload Identity Federation is better than a key file.

## Planned experiments

> **Status: results to be added.** The pipeline, eval set and analysis scripts are built and tested; the runs and human labelling below are next.

| # | Experiment | Method | Metric | Result |
|---|---|---|---|---|
| E1 | Judge vs human agreement (RQ1, H1) | Run the eval on `v1`, `v2` and `v4`, label all 38 rubric-graded answers blind with `python -m research.judge_agreement template ...`, then `compare` | Raw agreement, Cohen's κ with bootstrap 95% CI, judge false-pass rate | *results to be added* |
| E2 | Judge model and rubric wording | Repeat E1 with a smaller judge (`claude-haiku-5-5`) and with vaguer rubrics | Change in κ and false-pass rate | *results to be added* |
| E3 | Judge stability | Grade the same outputs 5 times | Fraction of verdicts that flip between runs | *results to be added* |
| E4 | Prompt-change regressions (RQ2, H2) | Compare `v1 → v2 → v4 → v3_regression`, plus single-rule ablations of `v4` (drop one rule at a time). The `v2 → v4` change is a real, observed regression fix | Per-category pass rate, flipped questions, exact McNemar p | *results to be added* |
| E5 | Gate sensitivity (H3) | For each ablation in E4, would the gate have blocked it with deterministic checks only vs with the judge? | Detection rate per check type | *results to be added* |
| E6 | Canary in practice | Run the `demo_regression` workflow 3 times | Time from deploy to rollback, % of traffic exposed | *results to be added* |

Planned follow-ups: a second human labeller to measure human-human agreement as the ceiling for the judge, and growing the eval set from real (anonymised) failure cases.

## Project structure

```
app/                 bot (retrieval + Claude call), versioned prompt loader, FastAPI
prompts/             v1, v2, v3_regression, v4 and active.txt (which one ships)
evals/               Promptfoo config, 50 questions, provider, per-category gate
research/            judge-vs-human agreement, regression diff, statistics
scripts/             downloads the pinned help-center snapshot
tests/               unit tests (run with no API key, Claude is faked)
.github/workflows/   eval gate on PRs, build + canary + promote/rollback, manual rollback
```

## Limitations

- 50 questions is enough for a release gate and for spotting large regressions, not for small effect sizes; the statistics in `research/` report uncertainty for this reason.
- The citation check confirms the right article was retrieved and shown as a source, not that every sentence is supported by it. Faithfulness is left to the judge rubric (and to E1 to check the judge).
- The canary eval sends the 50 questions to the canary's tagged URL directly. It does not yet compare live user metrics (error rate, escalation rate) between canary and stable.
- LLM outputs vary between runs, so categories graded by a judge allow one failure (or four of 32) rather than none.

## License and data

Code: MIT, see [LICENSE](LICENSE). The help-center content is downloaded at build time from GitHub Docs (CC BY 4.0) and is not stored in this repository; see [NOTICE.md](NOTICE.md). This is a personal research project, not affiliated with GitHub.
