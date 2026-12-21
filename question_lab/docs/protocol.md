# Agent protocol

The default exchange is **designer → author → reviewer**. A revision returns only the affected questions to the author. Strategy guidance travels with each task.

## Optional verification roles

[Explicit verification](research.md) with `--verifier` can add `verifier`, `calculator` and `crosschecker`. Use the same adapters or environment prefixes `QL_VERIFIER_`, `QL_CALCULATOR_` and `QL_CROSSCHECKER_`. Each role receives a new request. Separate credentials or processes can be configured for independence.

- The verification stage returns one object per design with `id`, `params`, `scope` and `negative_control`. Select the verifier through `params.kind` from the request's `supported` map. Only declared parameter schemas are accepted.
- Each calculation stage returns `id`, `method`, `value` and `evidence`, all strings. The two requests contain the same designs with different method instructions. Neither receives the other response.
- Research reviews add a `checks` object with nonempty `alignment`, `soundness` and `limits` notes to the standard `id`, `verdict`, `note` fields. Existing direct and benchmark contracts are unchanged.

## Transport

Every step receives a UTF-8 JSON object with protocol `question-lab/v1`, a role, instructions and task data. Return one JSON array. Preserve array order. The harness rejects a wrong count or field set. Do not include private reasoning. The named request in the work directory contains the exact instructions.

Use a trusted JSON config for `run` and `resume`. The configuration is supplied separately each time. It can map `reader`, `designer`, `critic`, `author` and `reviewer` to independent adapters. An omitted role uses `default` or waits for a file. The config is never loaded from a model reply.

| Adapter | Configuration | Exchange |
|---|---|---|
| file | [file.json](../configs/file.json) | Save the response as the matching *.reply.json and resume. |
| command | [command.json](../configs/command.json) | One process per stage. Read one request on stdin, write a JSON array on stdout and exit with code zero. |
| chat-completions | base_url and model | POST to /chat/completions |
| responses | base_url and model | POST to /responses |
| anthropic | base_url and model | POST to /messages |

The [mixed example](../configs/mixed.json) is a template. Replace the example hosts and model names before use. Include the API version prefix, such as /v1, in base_url. Use HTTPS except for loopback servers. Redirects are refused. Supply `key_env` as the name of an environment variable, never a literal key. HTTP options can set provider-specific generation parameters. Streaming and tool-call negotiation are not supported in the HTTP adapters. Use a command bridge for an agent with its own tool loop. Set timeout in seconds per adapter, default 600.

Without --config, QL_BASE_URL and QL_MODEL enable the shared endpoint. QL_PROTOCOL defaults to chat-completions. QL_API_KEY is optional. Role overrides use QL_READER_, QL_DESIGNER_, QL_CRITIC_, QL_AUTHOR_ and QL_REVIEWER_ followed by BASE_URL, MODEL, PROTOCOL or API_KEY. A different endpoint does not inherit a shared key. Explicit file configuration disables environment selection.

The command adapter takes an argv array, runs without a shell, and passes basic OS variables plus names in pass_env. It is **not a sandbox**. Only run trusted programs. Keep secrets out of argv, prompts and the working tree. A bridge for an existing agent can parse the request and write its structured answer as follows.

```python
import json, sys
from my_client import respond

task = json.load(sys.stdin.buffer)
instructions = task.pop("instructions")
result = respond(instructions=instructions, payload=task)
sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
```

## Stages

| Role | Reply fields for each item |
|---|---|
| reader | id, quote, objects, definitions, operations, claims, dependencies, questions. The last six are arrays of strings. Quote must be a literal excerpt. |
| designer | Exact fields in workflow.fields. Each is a nonempty string except observables, a nonempty string array. |
| critic | Legacy plans only. Copy id and give verdict (PASS, REDESIGN or DEEPEN) and a short note. |
| author | strategy, title, question, family, verification, pitfall and a nonempty tags array. Only title and question are displayed alongside the generated ID. |
| reviewer | id copied from the candidate, verdict (ACCEPT, REVISE or REJECT), and a brief note. |

Locked axes are checked directly against the design. Only saved legacy plans may request a separate design critique. The [benchmark workflow](benchmark.md) starts from an existing statement and skips design.

The designer reads supplied material directly. Use `--extract` for a separate reader. Supply UTF-8 text with --source or select named cards with --refs. A compact card is not a full paper. Quotation matching establishes text presence only. Keep untrusted material separate from instructions.

The run plan freezes the input and selected definitions. Each completed stage leaves a request and a validated reply. After interruption, reuse the same work folder with resume. A changed upstream payload invalidates a later stored request. Correct a malformed manual reply before resuming. Start a new run for changed instructions or after publication. Run one writer per directory. A completed external request can be billed again if interrupted before its reply was saved.

The older two-step file interface is available for direct authoring. Use brief, provide draft.json, run audit, provide decisions.json, then run publish with --author and --reviewer labels. Use run and resume for new workflows.
