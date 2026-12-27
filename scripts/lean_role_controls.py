"""Balanced positive/negative source-reading controls, outside the hard-set score."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_recursive import _chat
from codecompass_slice.lean_role_context import role_context, verification_session
from codecompass_slice.lean_roles import REVIEW, VERIFY, _messages, role_config
from codecompass_slice.lean_slots import IsolatedSlots
from scripts.lean_recursive_benchmark import SliceQueryService, collect

# Each variant is a claim about the literal source, independent of mathematical equivalence.
CASES = {
    1: (
        "Welcher Beweisterm steht in riemannZeta_eq_zero_re?",
        "Der Beweisterm ist {} [1].",
        "riemannHypothesis",
        "star_inequality",
    ),
    2: (
        "Auf welches Argument wird New.zeta_zeros_on_line hier angewandt?",
        "Das Argument ist {} [1].",
        "New.grh",
        "New.zeros_on_line",
    ),
    4: (
        "Welche obere Schranke für ε steht in der Voraussetzung?",
        "Vorausgesetzt wird {} [1].",
        "ε < 1 / 100",
        "ε < 1 / 10",
    ),
    5: ("Welcher Exponent steht bei D.logB im Ziel?", "D.logB hat den Exponenten {} [1].", "2", "3"),
    10: ("Welche Bedingung an z gibt h an?", "Die Bedingung lautet {} [1].", "z ≤ A", "z > A"),
    12: ("Welcher Faktor steht vor rexp v auf der rechten Seite des Ziels?", "Der Faktor ist {} [1].", "2", "7"),
}


def controls(rows, server, *, trailing=False, thinking=0):
    items = {r["i"]: r["reply"] for r in rows}
    answers = []
    with IsolatedSlots(server) as slots:
        for i, (question, template, positive, negative) in CASES.items():
            reply = dict(items[i], question=question)
            with verification_session():
                for role, field, instruction in (("critic", "draft", REVIEW), ("verifier", "candidate", VERIFY)):

                    def ask(messages, choices, *, limit=1):
                        return slots.request(role, _messages(role, messages), choices, limit=limit)["content"]

                    bundle = role_context(reply, role, role_config()[role], ask)
                    for truth, term in ((True, positive), (False, negative)):
                        claim = template.format(term)
                        data = dict(question=question, sources=bundle["context"], **{field: claim})
                        payload = json.dumps(data, ensure_ascii=False)
                        if trailing:
                            payload += (
                                "\nCheck the given answer against the cited source. "
                                "Reply 1 for supported or 0 for wrong or unsupported. Verdict:"
                            )
                        response = slots.request(
                            role, _messages(role, _chat(instruction, payload)), list("01"), limit=1, thinking=thinking
                        )
                        vote = response["content"]
                        if vote not in ("0", "1"):
                            raise RuntimeError("Invalid review vote")
                        answers.append(
                            dict(
                                i=i,
                                role=role,
                                question=question,
                                claim=claim,
                                expected=truth,
                                accepted=vote == "1",
                                thinking_tokens=response.get("thinking_tokens", 0),
                                thinking_capped=response.get("thinking_capped", False),
                            )
                        )
    return answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "index", "server", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--trailing", action="store_true")
    parser.add_argument("--thinking", type=int, default=0)
    args = parser.parse_args()
    rows = list(collect(SliceQueryService(repo_root=args.repo, index_path=args.index)))
    with open(args.output, "x", encoding="utf-8") as out:
        json.dump(
            controls(rows, args.server, trailing=args.trailing, thinking=args.thinking),
            out,
            indent=2,
            ensure_ascii=False,
        )
