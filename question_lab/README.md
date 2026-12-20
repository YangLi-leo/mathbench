# Question Lab

A standalone harness for mathematical problem design, authoring and independent review. Bring a JSON-speaking agent, a local executable, an HTTP model endpoint, or a person coordinating file exchanges. No solver, account or third-party runtime packages are required.

[Project overview](../README.md) · [中文使用说明](README.zh.md) · [Agent protocol](docs/protocol.md) · [Research sources](SOURCES.md) · [Strategies](STRATEGIES.md)

## Try a recorded example

From the source directory with Python 3.10 or later, run

```shell
python examples/replay.py runs/grid
python -m unittest
```

The replay drives the file interface using one recorded design, design check, draft and review. Read `runs/grid/batch/public/questions.md` for the question and `runs/grid/batch/private/review.json` for its design and checks. Replay never contacts a model. Choose a new directory for another run.

Install the core CLI with `python -m pip install .` or run `python -m qlab` directly. The installed entry point is `question-lab`. Example files, catalog importers, tests and numerical utilities live in the source distribution.

## Design a new question

```shell
python -m qlab list
python -m qlab list workflows
python -m qlab list strategies --subject algebraic_topology
python -m qlab run --work runs/new --config configs/file.json --workflow object --subjects convex_geometry --strategies random_geometry --language English
python -m qlab resume --work runs/new --config configs/file.json
```

At each pause, give the named request to the appropriate agent. Save its JSON array as the requested reply before resuming. Prompt instructions and strategy cards are in Chinese. The language option controls the requested output. For automation, replace the file configuration with a trusted [adapter configuration](docs/protocol.md).

| Workflow | Design task |
|---|---|
| object | Choose an object, an action, one or more observables and a target. Check degeneracy before drafting. |
| transform | Vary one structural feature of a supplied problem. |
| experiment | Use supplied observations to propose a falsifiable conjecture and a holdout check. |
| construction | Define constraints, a submission format and a verifiable certificate. |
| counterexample | Separate existence, minimum size and enumeration up to equivalence. |
| literature | Extract grounded definitions and claims, then formulate an independent extension. |
| open | Specify an unresolved statement with proof and refutation criteria. |
| cross | Give two or more subjects essential roles in one problem. |
| benchmark | Turn an existing theorem into a blind proof, decision or value-recovery task. [Import and review](docs/benchmark.md) · [Example questions](examples/benchmark/public/questions.md) |
| direct | Skip the design stage and use strategy guidance directly. |

Choose a subject independently of the strategy, prerequisites and difficulty. Multiple subjects and strategies form a Cartesian product by default. Add `--combine` to combine subjects inside each task. Use `--count` for repetitions. With only a subject and the direct workflow, its recommended strategies are used. A single stage processes a batch, so keep each batch within your agent's context window.

```shell
python -m qlab run --config configs/file.json --work runs/algebra --workflow cross --subjects algebraic_topology linear --combine --strategies cup_product --profile graduate-hard
python -m qlab --pack configs/extension.json run --config configs/file.json --work runs/custom --workflow inverse --subjects tomography --strategies ambiguity
```

Use `--axes configs/axes.json` to lock selected design values in object mode. Each locked value must be returned verbatim. An independent critic screens object designs for meaning, degeneracy, feasibility and mathematical value. A return for redesign or deepening affects only the flagged items. Only passing designs go to the author. The design stage and the draft stage each allow up to the configured number of extra rounds. Leave fields out for the agent to choose. A custom pack can add subjects, strategies and workflow fields without changing the core. See [the extension example](configs/extension.json).

## What acceptance means

Only ACCEPT decisions produce candidates. REVISE goes back to the author with feedback for up to `--revisions` extra rounds (default one). A rejected or unresolved draft stays in the work directory. Only distribute the public folder. The full directory contains source material, drafts and review notes. Agents with host access can read local files unless you isolate them.

A review is a judgement about the problem statement. Mathematical proof, originality, empirical difficulty and a formal certificate require separate checks. For a blind evaluation, split related problems by family and keep the private artifacts outside the solver's reach.

## Development

The runtime uses the standard library. Run `python -m unittest` from a checkout. Optional style checks use `ruff check` and `ruff format --check`. The offline tests use fixture data and mock HTTP responses. They make no paid requests.
