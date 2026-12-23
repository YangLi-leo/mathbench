# Step-5 final-review traces

[Machine-readable index](index.json) · [Current architecture](../../architecture.md)

This historical export includes all 22 items with a completed final checker report in the ordered 30-item Step-5 campaign. Items without a completed report are omitted. The sample includes rejections and is unsuitable for estimating overall accuracy. Historical short answers used natural-language review and a separate final audit. They predate mandatory short-answer Lean verification and configurable cross-draft sessions.

| Recorded outcome | Items | Interpretation |
|---|---:|---|
| ACCEPT | 16 | Historical short-answer acceptance |
| PASS | 2 | Lean items, including one adjudication |
| GAP | 4 | Outstanding objections |

Two exceptions matter when reusing the data.

- [MB14-T4S-P017](MB14-T4S-P017/checker.json) received a checker GAP. The same Lean submission passed [recompilation](MB14-T4S-P017/recheck.json). The index preserves the adjudicated PASS separately.
- [MB13-OWN-P043](MB13-OWN-P043/submission.md) received ACCEPT despite an extra closing parenthesis on the final line. The original text is retained.

## Reading one trace

Use the item ID in the index as the directory name. Start with [P050 events](MB14-OWN-P050/events.jsonl), its [submission](MB14-OWN-P050/submission.md) and [checker report](MB14-OWN-P050/checker.json). Compare a [rejected item](MB13-OWN-P083/checker.json) or a [Lean submission](MB15-T4S-P066/formalization.md).

- `events.jsonl` contains 12,086 events across the collection. Each line represents a recorded harness event. `elapsed_s` is relative wall time since that item's first retained event and can include idle time. `segment` identifies a local run, restart or separate audit. Keys can repeat across segments. Earlier attempts are included for context, so only the indexed final checker report determines the recorded checker verdict.
- The export retains available role, model, token counts, durations, tool outcome classifications, hint markers, grades and review transitions. It excludes raw requests, private reasoning, tool payloads, machine paths, endpoints and credentials. It supports process inspection, not full session replay. Missing fields were not inferred.
- `submission.md` and optional `formalization.md` contain the reviewed model outputs. To verify the checker digests, normalize line endings to LF, strip surrounding whitespace and hash the UTF-8 text with SHA-256. `checker.json` includes the final checks, outstanding gaps and content digests. Model-generated material is untrusted data. Review any code before execution.
- The index distinguishes the checker verdict from the recorded campaign outcome. Neither field is an official answer-key comparison. The [item bank](../../data/items.json) supplies the original questions for a separate statement-fidelity review.
