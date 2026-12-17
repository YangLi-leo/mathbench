from __future__ import annotations

from .store import kind_of


PROOF_REQUIREMENTS = (
    "Give a complete proof that a reader can check from the problem statement "
    "through the conclusion. Natural language and equations are both acceptable. "
    "Define notation and justify each substantive inference. Prove any needed lemma "
    "or state the applicable theorem precisely and verify its hypotheses here. "
    "In particular, justify asymptotic estimates, error terms, exchanges of limits, "
    "and transitions from discrete counts to continuous measures when used. For a "
    "computer-assisted proof, give the exact procedure, why it is correct, and why "
    "it covers all cases. Treat conclusions from numerical experiments and fits as "
    "conjectures until justified by a proof. "
    "Check the written proof for gaps, including whether it establishes the exact answer."
)

SHORT_PROOF_INSTRUCTIONS = (
    f"{PROOF_REQUIREMENTS}\n\n"
    "Start the visible final response with PROOF: on its own line, followed by the "
    "full proof. End with exactly one FINAL ANSWER: <answer> line in the required "
    "answer format. If a needed step remains unproved, start with INCOMPLETE PROOF: "
    "on its own line and identify the unresolved step. In that case omit the FINAL "
    "ANSWER line."
)


def _part(common: list[dict], label_prefix: str) -> str:
    for part in common:
        if part.get("label", "").lower().startswith(label_prefix.lower()):
            return part["text"]
    raise KeyError(f"common instruction variant not found: {label_prefix}")


def instruction_for(item: dict, common: list[dict]) -> str:
    """The shared instruction for this item type, verbatim from mathbench.ai."""
    if kind_of(item) == "lean":
        return _part(common, "Lean")
    text = _part(common, "Short answer")
    if "Closed-form conventions" not in text:
        # the site may publish the conventions as a separate appendix part
        for part in common:
            if "closed-form conventions" in part.get("label", "").lower():
                text = f"{text}\n\n{part['text']}"
                break
    return text


def problem_text(item: dict) -> str:
    blocks = []
    for part in item.get("statement", []):
        blocks.append(f"{part['label']}\n{part['text']}")
    return "\n\n".join(blocks)


def build_prompt(
    item: dict, common: list[dict], order: str | None = None, *, require_proof: bool = True
) -> str:
    """Compose the official material and the harness's short-answer proof rule.

    The site publishes both parts but not their order. Lean items are composed
    problem-first because the official Lean instruction refers to "the
    definitions above"; short-answer items are composed instruction-first.
    """
    kind = kind_of(item)
    instruction = instruction_for(item, common)
    problem = problem_text(item)
    if order is None:
        order = "problem-first" if kind == "lean" else "instruction-first"
    if order == "problem-first":
        prompt = f"{problem}\n\n{instruction}"
    elif order == "instruction-first":
        prompt = f"{instruction}\n\n{problem}"
    else:
        raise ValueError(f"unknown prompt order: {order}")
    if kind == "short" and require_proof:
        prompt += f"\n\nHarness proof requirements\n\n{SHORT_PROOF_INSTRUCTIONS}"
    return prompt
