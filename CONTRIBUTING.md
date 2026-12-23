# Contributing to MathBench

Read the [architecture](architecture.md) before changing a workflow. For external contributions, fork the repository, branch from the current `main`, open a pull request, address review comments and let a maintainer merge. Contributors with write access can use a topic branch in this repository.

## Review policy

- Changes to `main` should go through a pull request with at least one independent approval and all conversations resolved. Prohibit force pushes and deletion of `main`. The owner or a delegated maintainer decides whether to merge. Authors cannot approve their own changes.
- Prefer squash merging. Delete the merged topic branch in this repository. Fork owners control their own branches.
- Include the motivation, affected files, verification steps and remaining limitations. Run `python -m unittest discover -s tests` from the root and report skips. Explain changes to session state, retry behavior and terminal outcomes.
- For new or changed problems, translations, answer syntax, reference material or scoring rules, obtain a mathematical review of assumptions, domains, exceptional cases and requested output. Include provenance and permission to redistribute.
- Changes to Lean statements, binders, tools or grading also require a Lean reviewer to inspect the exact declaration, reproduce compilation and check assumptions, placeholders and axiom dependencies. One independent reviewer may cover both specialties if qualified. Include a negative case that must fail.
- For evaluation records, document the model, protocol, selection criteria and exclusions. Keep original verdicts distinct from later adjudications. Do not publish raw API payloads, private reasoning, credentials, private endpoints, machine paths or unreviewed logs.
- Add `CODEOWNERS` when maintainers agree on stable, eligible reviewers for the item bank, Lean tooling and Question Lab. Until then request reviewers manually. Do not enable mandatory code-owner review without verified owners.

## Owner checklist

This is the intended policy. Repository files cannot establish the live GitHub settings. A coding agent can prepare docs, tests and branches. The owner or an authorized administrator must apply and verify the settings below.

1. Confirm at least one other eligible reviewer has write access before requiring approval. Confirm that the repository plan supports branch rulesets.
2. Open **Settings → General → Pull Requests**. Enable **Allow squash merging**, disable merge commits and rebase merging for a squash-only policy, and enable **Automatically delete head branches**.
3. Open **Settings → Rules → Rulesets → New ruleset → New branch ruleset**. Name it `Protect main`. Set **Enforcement status** to **Active**, leave the bypass list empty, and use **Target branches → Add target → Include by pattern** with `main`.
4. Enable **Restrict deletions**, **Block force pushes** and **Require a pull request before merging**. Set **Required approvals** to **1**. Enable **Require conversation resolution before merging** and **Dismiss stale pull request approvals when new commits are pushed**. Select **Squash** if a merge-method selector is shown. Leave required status checks and code-owner review off for now. Save the ruleset.
5. If rulesets are unavailable, use **Settings → Branches → Add branch protection rule** for `main`. Require pull requests, one approval, dismissal of stale approvals and resolved conversations. Enable **Do not allow bypassing the above settings**. Leave **Allow force pushes** and **Allow deletions** unchecked.
6. Verify the rule applies to `main` and a test PR cannot merge before approval or with unresolved threads. Confirm squash is available. Do not test protection by deleting or force-pushing the branch.

## CI follow-up

Introduce offline Python regression tests, target fingerprint checks, pinned Lean compilation, Mermaid rendering and secret scanning. After the checks are stable, select their actual job names under **Require status checks to pass**. CI setup is a follow-up and does not block this documentation change.
