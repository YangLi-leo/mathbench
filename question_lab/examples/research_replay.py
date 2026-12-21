"""Offline demonstration of the file protocol. These fixtures do not call an LLM."""

import sys
from decimal import Decimal, localcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qlab import core, research, workflow

SOURCE = "Calibration example. Two points (0,0),(1,0) in the unit square have minimum squared distance 1."
CASES = {
    "closed_form": (
        "real_analysis",
        "Logarithmic integral",
        "Find a closed form for the integral of 1/(1+x) over [0,1]. Use the allowed integer expression tree with ln, exp, sqrt and arithmetic.",
        dict(
            object="1/(1+x)",
            action="integrate on [0,1]",
            observables=["integral"],
            target="finite closed form",
            domain="positive integrand",
            admissible="elementary expressions",
            literature="Calibration only, no novelty claim.",
        ),
        dict(kind="expression", digits=24),
        ["ln", 2],
    ),
    "improvement": (
        "convex_geometry",
        "Separated points",
        "Give two rational points in the unit square whose squared Euclidean distance strictly exceeds 1. Submit a list of coordinate pairs.",
        dict(
            source_id="local",
            quote=SOURCE,
            baseline="1",
            metric="minimum squared distance",
            direction="maximize",
            assumptions="two rational points in the unit square",
            target="strict improvement",
        ),
        dict(kind="packing", count=2, dimension=2),
        [[0, 0], [1, 1]],
    ),
    "unknown_construction": (
        "combinatorics",
        "Orthogonal squares",
        "Exhibit two mutually orthogonal Latin squares of order 3 on symbols 0,1,2 as an array of matrices, or prove impossibility.",
        dict(
            object="Latin squares",
            constraints="order 3; orthogonal pair",
            target="existence",
            submission="array of two matrices",
            verifier="row, column and pair uniqueness",
            nonexistence="separate proof review",
        ),
        dict(kind="latin", order=3, count=2),
        [[[(i + k * j) % 3 for j in range(3)] for i in range(3)] for k in (1, 2)],
    ),
    "certificate": (
        "algebraic_geometry",
        "Empty intersection",
        "For f=xy-1 and h=x, provide rational polynomial multipliers g,k with fg+hk=1 to certify that f and h have no common complex zero. Encode each term as [coefficient,[x power,y power]].",
        dict(
            statement="no common complex zero",
            assumptions="rational coefficients",
            witness="two multipliers",
            identity="fg+hk=1",
            verification="exact expansion",
            scope="emptiness",
        ),
        dict(
            kind="nullstellensatz",
            variables=2,
            generators=[[[1, [1, 1]], [-1, [0, 0]]], [[1, [1, 0]]]],
        ),
        [[[-1, [0, 0]]], [[1, [0, 1]]]],
    ),
    "exact_value": (
        "probability",
        "Coin tosses",
        "Three fair coins are tossed independently. Give the exact probability of exactly one head as a fraction.",
        dict(
            object="three fair coins",
            action="toss independently",
            observables=["head count"],
            target="probability of one head",
            domain="eight equally likely outcomes",
            method="enumeration and binomial formula",
        ),
        dict(kind="rational"),
        "3/8",
    ),
    "proof": (
        "number_theory",
        "Consecutive integers",
        "Prove that n(n+1) is even for all integers n. Submit a proof as text.",
        dict(
            statement="2 divides n(n+1)",
            assumptions="integer n",
            target="universal proof",
            proof_obligations="both parities",
            formalization="integer divisibility",
        ),
        dict(kind="proof", protocol="Check both parity cases over the integers."),
        "One of two consecutive integers is even.",
    ),
}


def replay(root, mode):
    w = Path(root) / mode
    subject, title, question, design, params, answer = CASES[mode]
    material = SOURCE if mode == "improvement" else ""
    job = core.brief(["design"], "calibration", "fixture", material, subjects=[subject])
    job["language"] = "English"
    workflow.configure(job, mode, verifier=params["kind"])
    w.mkdir(parents=True)
    core.save(w / "plan.json", dict(job=job, revisions=1))
    run = workflow.Run(w, {})
    run.execute()

    def reply(stage, row):
        core.save(w / (stage + ".reply.json"), [row])
        run.execute()

    reply(
        "design",
        dict(
            design,
            well_posed=question,
            nontrivial="Small calibration instance",
            extension="Vary the dimension or parameters.",
        ),
    )
    reply(
        "verification",
        dict(
            id="V-1",
            params=params,
            scope=research.SPECS[params["kind"]],
            negative_control="Reject a malformed or empty submission.",
        ),
    )
    if mode in ("closed_form", "exact_value"):
        with localcontext() as ctx:
            ctx.prec = 70
            if mode == "closed_form":
                a, b = Decimal(2).ln(), sum(Decimal(1) / (k * 2**k) for k in range(1, 200))
                methods = ["Antiderivative ln(1+x)", "Sum 1/(k 2^k), tail smaller than 2^-199"]
            else:
                a, b = "3/8", "6/16"
                methods = ["Enumerate HTT,THT,TTH out of eight", "Binomial(3,1)/2^3"]
            for role, m, v in zip(("calculator", "crosschecker"), methods, (a, b), strict=True):
                reply(role, dict(id="V-1", method=m, value=str(v), evidence=m))
    reply(
        "author-0",
        dict(
            strategy="design",
            title=title,
            question=question,
            family=mode,
            verification="Use the supplied verifier protocol.",
            pitfall="Check the domain.",
            tags=[subject],
        ),
    )
    key = core.identify(question)
    reply(
        "review-0",
        dict(
            id=key,
            verdict="ACCEPT",
            note="Calibration fixture.",
            checks=dict(
                alignment=title,
                soundness="Check all conditions in the statement.",
                limits=research.SPECS[params["kind"]],
            ),
        ),
    )
    core.save(w / "answer.json", dict(id=key, answer=answer))
    return research.assess(w / "batch", w / "answer.json", w / "archive" / "attempt-1.json")


if __name__ == "__main__":
    for name in CASES:
        replay(sys.argv[1], name)
