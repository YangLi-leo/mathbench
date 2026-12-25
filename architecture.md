# MathBench architecture

[README](README.md) · [Contribution rules](CONTRIBUTING.md) · [Historical Step-5 traces](evaluations/step5/README.md)

Follow a solid arrow to see the input or decision that moves a run forward. Dotted edges show evidence or checks outside the solve loop. A reviewed translation states the question in Lean. It supplies no answer.

## Components

```mermaid
flowchart TB
  subgraph Data["Problem data"]
    Items["data/items.json"]
    Targets["data/short_targets/"]
  end
  subgraph Core["mathbench/"]
    Store["store.py and prompt.py"]
    Client["api.py"]
    Lean["leanenv.py and grade.py"]
    Runner["runner.py"]
    Cloud["tra.py"]
  end
  subgraph Proof["scripts/proof/"]
    Batch["batch.py"] -->|one item| Run["harness.py"]
    Run -->|draft and gaps| Review["blueprint.py and review_checklist.py"]
    Run -->|final answer| Bind["short_target.py"]
    Run -->|local jobs| Worker["math_worker.py"]
    Run -->|progress| Coach["checkpoints.py"]
    Run -->|usage| Stats["runstats.py"]
  end
  Items --> Store
  Store -->|statement only| Cloud
  Cloud -->|one Session per item| TRA["TRA CLI"]
  TRA -->|response| Cloud
  Cloud -->|collected submission via mb.py grade| Lean
  Store -->|task| Run
  Client -->|model replies| Run
  Runner -->|Lean tool schemas| Run
  Targets --> Bind
  Bind -->|fixed theorem| Run
  Run -->|proof| Lean
  Stats -.-> Logs["Local run artifacts"]
  Run -.-> Logs
  Tests["tests/"] -.-> Run
  Lab["question_lab/"] -->|author and review| Candidates["Candidate questions"]
```

- [store.py](mathbench/store.py) loads items. [prompt.py](mathbench/prompt.py) assembles the statement and common instructions. [api.py](mathbench/api.py) configures model clients and handles provider protocols. [runner.py](mathbench/runner.py) also supports general agent runs. The proof harness owns its own role loop.
- [tra.py](mathbench/tra.py) pins a published Agent version for a batch. Each item has one Session and one original question. Resume reads existing Sessions. The local grader owns verdicts. [Run and recovery guide](README.md#run-with-a-tra-cloud-agent).
- [batch.py](scripts/proof/batch.py) starts ordered no-reference runs. [harness.py](scripts/proof/harness.py) allocates a per-item directory, starts a worker, dispatches model calls and records outcomes. [checkpoints.py](scripts/proof/checkpoints.py) monitors progress and delivers eligible hints. [runstats.py](scripts/proof/runstats.py) accounts for roles, tools, grading and routing.
- [Question Lab](question_lab/README.md) has its own designer, author, reviewer and optional research checks. A candidate needs a separate decision to enter the item bank. Running the solver never publishes a candidate.
- [Tests](tests/) exercise the harness, review rules, API transport and math tools. The [direct_model_eval/ workspace](https://github.com/shaojunao/mathbench/tree/02597f54e7368354cf656eaf3d5cf72b32d8c63b/direct_model_eval) lives on the separate `direct-model-eval-baseline` branch. Its reports document direct model runs. They do not imply a harness review. This branch stores a separate [historical Step-5 export](evaluations/step5/README.md).

## One item

```mermaid
flowchart TD
  Load["Load item and role settings"] --> S["Solver writes a complete natural-language proof"]
  S -->|formal problem| B["Validate blueprint and dependencies"]
  B -->|invalid| S
  B -->|valid| R["Reviewer checks the current proof and prior gaps"]
  S -->|short answer| R
  R -->|GAP| S
  R -->|accepted short proof| T["Bind FINAL ANSWER to the reviewed target"]
  T -->|missing or unsupported| P["Pending or unsupported"]
  T -->|bound goal| F["Formalizer"]
  R -->|accepted formal proof| F
  F -->|mathematical gap| S
  F -->|submission| L["Lean compilation and axiom checks"]
  L -->|diagnostics| F
  L -->|pass| C["Fresh final checker"]
  C -->|ACCEPT| A["PASS"]
  C -->|GAP and revisions enabled| S
  C -->|GAP and pause enabled| G["Paused item"]
```

**Short answers.** [short_target.py](scripts/proof/short_target.py) checks the statement fingerprint and target digest. It converts supported exact expressions into a fixed `MBAnswer` and adds necessary domain obligations. The proof must establish `MBTarget MBAnswer` and any guards. Missing targets yield `LEAN_TARGET_PENDING`. Unsupported expressions yield `LEAN_ANSWER_UNSUPPORTED`. A standalone format check cannot award a proof pass.

**Formal problems.** [blueprint.py](scripts/proof/blueprint.py) validates the proof plan and prepares local Mathlib search candidates. The formalizer uses the supplied definitions and theorem. Missing lemmas lead to further local search. [grade.py](mathbench/grade.py) and [leanenv.py](mathbench/leanenv.py) check the submission against the fixed declaration, compilation diagnostics, placeholders, axiom dependencies and any required commitment.

**Sessions.** `--solver-session` and `--reviewer-session` independently accept `continue` (default) or `fresh`. Each role has a separate history within one item. A fresh solver receives the task, previous submission and feedback. [review_checklist.py](scripts/proof/review_checklist.py) carries open objections into review even with fresh sessions. The final checker sees the original problem and submission, including the bound target where applicable, without earlier verdicts, reference or role histories.

**Termination.** With `--pause-after-final`, one final review ends the item. Approval yields `PASS`, a rejected submission yields `GAP`, and an unusable final checklist can yield `REVIEW_INCOMPLETE`. Without this option a final GAP normally returns to revision. Invalid problems, limits and exceptions can end a run earlier. Batch appends each result to `batch.jsonl` and proceeds after an item pause or a handled local failure. An API exception is recorded and re-raised, stopping the batch.

## Evidence and trust boundaries

Under `runs/proof/<run-id>/`, inspect these files when the corresponding stage ran.

| Evidence | Use |
|---|---|
| `case.json`, `status.json` | Role configuration, session settings and terminal verdict |
| `events.jsonl`, `stats.json`, `loop_reviews.jsonl` | Event order, resource use and monitor activity |
| `draftN.md`, `checkN.json`, `pending_gaps.json` | Submitted argument and reviewer decisions |
| `boundN.json` or `reviewed/` | Fixed short goal or reviewed blueprint version |
| `formalizeN.md`, `gradeN.json`, `gradeN.meta.json` | Lean submission, grade and attempt mapping |
| `finalN.json` | Independent assessment and submission digests |

The model client can contact its configured provider. Mathematical tools run locally. [math_worker.py](scripts/proof/math_worker.py) offers restricted computation without network tools. Lean search uses local Mathlib. Tool restrictions alone do not establish operating-system isolation. No-reference mode withholds a worked solution. The proof harness does not need a secret answer key.

A **statement-fidelity audit** compares the original question, conditions, types and requested conclusion against the formal goal. A **process-trace audit** checks who submitted what, in what order, and how tools and reviews affected the outcome. A successful compilation can still concern a mistranslated statement. A plausible trace alone cannot establish a theorem. Keep raw runs local and publish only reviewed, sanitized evidence.
