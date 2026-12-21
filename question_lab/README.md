# Question Lab

[中文使用说明](README.zh.md) · [Strategies](STRATEGIES.md) · [Research sources](SOURCES.md)

A standalone harness for mathematical problem design, authoring and independent review. Bring a JSON-speaking agent, a local executable, an HTTP model endpoint, or a person coordinating file exchanges. No solver, account or third-party runtime packages are required.

**Subject × strategy → designer → author → independent reviewer → candidate bank.**

The designer reads any supplied material, selects the mathematical structure and proposes a way to check answers. The author writes the question and the reviewer checks its definitions, mathematical substance and evaluation criteria. A reference answer is optional.

## Quick start

From this directory, use Python 3.10+ and a fresh work directory. Try `python examples/replay.py runs/demo` for an offline example. For a new question, run the commands below. Before each resume, save the agent's JSON reply at the printed path. Use a fresh session for review.

```shell
python -m qlab list subjects
python -m qlab list strategies
python -m qlab run --work runs/shape --subjects convex_geometry --strategies object --config configs/file.json
python -m qlab resume --work runs/shape --config configs/file.json
```

## Choose a strategy

- `object` combines an object, an action or constraint, one or more observables and a target. The reviewer checks for degeneracy.
- `literature --source paper.txt` asks the designer to distinguish source claims from new questions. Supply a local UTF-8 excerpt with its attribution.
- `transfer` and `experimental` use a supplied problem or data. For an open claim use `open_proof`.
- `closed_form`, `improvement`, `unknown_construction`, `certificate`, `exact_value` and `proof` use the same three roles.

Use `--combine` with several subjects for one interdisciplinary task per strategy. Multiple strategies create separate tasks. Use `--focus` to refine a single task and `--language English` to request English questions.

[Agent adapters](docs/protocol.md) support file, command and API exchanges. Optional flags add independent extraction (`--extract`), locked design checks (`--axes`) or [submission verification](docs/research.md) (`--verifier`). See [blind tests](docs/benchmark.md) for existing theorem statements and [extension packs](configs/extension.json) for custom strategies.

## What acceptance means

Only ACCEPT decisions produce candidates. REVISE goes back to the author with feedback for up to `--revisions` extra rounds (default one). A rejected or unresolved draft stays in the work directory. Only distribute the public folder. The full directory contains source material, drafts and review notes. Agents with host access can read local files unless you isolate them.

A review is a judgement about the problem statement. Mathematical proof, originality, empirical difficulty and a formal certificate require separate checks. For a blind evaluation, split related problems by family and keep the private artifacts outside the solver's reach.

## Development

The runtime uses the standard library. Run `python -m unittest` from a checkout. Optional style checks use `ruff check` and `ruff format --check`. The offline tests use fixture data and mock HTTP responses. They make no paid requests.
