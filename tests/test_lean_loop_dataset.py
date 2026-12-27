"""Private training export checks with synthetic paired traces, no live inference."""

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import lean_loop_dataset as loops
from scripts.lean_loop_dataset import fingerprint


def example(q):
    task = fingerprint(q.casefold())
    case = dict(
        q=q,
        manifest="s",
        revision="r",
        i=1,
        review={k: dict(score="1111", note="ok") for k in ("initial", "first", "fallback", "alternate")},
    )
    traces = []
    for policy in loops.POLICIES:
        settings = {r: dict(limit=200, thinking=0, temperature=0, memory="off") for r in loops.ROLES}
        calls = []
        previous = None
        arts = dict(revisions=[])
        for i, (turn, stage, role) in enumerate(
            [
                (0, "independent", "critic"),
                (0, "draft", "creator"),
                (1, "revision", "creator"),
                (2, "revision", "creator"),
            ]
        ):
            model = "qwen" if turn == 0 or (turn == 2 and policy == "alternate") else "dory"
            messages = [
                dict(role="system", content="private"),
                dict(role="user", content=json.dumps(dict(question=q, sources="source", feedback="veto", turn=turn))),
            ]
            output = f"{role} {turn} {model}"
            art = dict(text=output, rejected="verifier")
            if turn:
                arts["revisions"].append(art)
            else:
                arts[role] = art
            inf = dict(
                model=model,
                slot=loops.ROLES.index(role),
                lora=None,
                template=model,
                tokens_evaluated=5,
                tokens_predicted=3,
                stop_type="eos",
            )
            row = dict(
                schema="codecompass.role_trace.v1",
                run_id=q + policy,
                manifest="s",
                index=i,
                task=task,
                previous=previous,
                stage=stage,
                role=role,
                round=turn,
                status="unreviewed",
                choices=None,
                output=output,
                settings=settings[role],
                messages=messages,
                inference=inf,
            )
            previous = row["id"] = fingerprint(row)
            traces.append(row)
            args = dict(limit=200, temperature=0, turn=turn, thinking=0)
            calls.append(
                dict(
                    **inf,
                    role=role,
                    stage=stage,
                    round=turn,
                    shared=turn < 2,
                    request_sha256=fingerprint([role, messages, None, args]),
                )
            )
        case[policy] = dict(artifacts=arts, calls=calls, settings=settings)
    return case, traces


class LoopTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "report.json"
        self.archive = self.root / "private.zip"
        self.case, self.rows = example("Question")
        self.save()

    def save(self):
        self.source.write_text(json.dumps(dict(cases=[self.case], rubric=["test"])))
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("candidates.jsonl", "".join(json.dumps(r) + "\n" for r in self.rows))

    def test_blind_holdout(self):
        dest = self.root / "out"
        out = loops.build(self.source, self.archive, dest)
        self.assertEqual((out["path_entries"], out["physical_calls"], out["shared"]), (8, 5, 3))
        self.assertEqual(out["ungraded_critic"], 1)
        self.assertEqual(out["training"], "deferred")
        self.assertEqual(out["role_examples"]["creator"]["train"], 0)
        self.assertEqual(dest.stat().st_mode & 0o077, 0)
        self.assertEqual((dest / "blind.jsonl").stat().st_mode & 0o077, 0)
        for line in (dest / "blind.jsonl").read_text().splitlines():
            self.assertEqual(set(json.loads(line)), {"question", "sources", "draft", "id"})
            self.assertNotIn("veto", line)
        with self.assertRaises(FileExistsError):
            loops.build(self.source, self.archive, dest)

    def test_explicit_reviews(self):
        loops.build(self.source, self.archive, self.root / "probe")
        plan = self.root / "plan.json"
        plan.write_text(json.dumps(dict(tasks={self.rows[0]["task"]: "f"}, families={"f": "train"})))
        scores = [json.loads(line) for line in (self.root / "probe/scores.jsonl").read_text().splitlines()]
        reviews = self.root / "reviews.json"

        def save(note):
            reviews.write_text(
                json.dumps(
                    {
                        row["id"]: dict(decision="approve", score="1111", reviewer="r", version="1", note="ok")
                        if row["variant"] == "initial"
                        else dict(decision="grade_only", score="0000", reviewer="r", version="1", note=note)
                        for row in scores
                        if row["variant"] in ("initial", "critic", "first")
                    }
                )
            )

        save("unsupported")
        out = loops.build(self.source, self.archive, self.root / "out", plan, reviews)
        self.assertEqual(out["independent_grades"], 3)
        self.assertEqual(out["disagreements"], 1)
        self.assertEqual(out["excluded_role_targets"]["grader_dispute"], 1)
        self.assertEqual(out["role_examples"]["creator"]["train"], 1)
        self.assertEqual(out["role_examples"]["critic"]["train"], 0)
        self.assertEqual(out["role_examples"]["grader"]["train"], 2)
        self.assertEqual(out["training"], "deferred")
        reviews.write_text('{"unknown":{}}')
        with self.assertRaises(ValueError):
            loops.build(self.source, self.archive, self.root / "bad", plan, reviews)

    def test_wrong_slots_memory_adapter_and_prompt(self):
        c = self.case["fallback"]["calls"][0]
        for field, value in [
            ("slot", 1),
            ("lora", "foreign"),
            ("model", "dory"),
            ("request_sha256", "x"),
            ("shared", False),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                loops.verify_call(self.rows[0], {**c, field: value}, self.case, "fallback")
        self.rows[0]["settings"]["memory"] = "recall"
        with self.assertRaises(ValueError):
            loops.verify_call(self.rows[0], c, self.case, "fallback")

    def test_invalid_archive(self):
        self.rows[1]["output"] = "changed"
        self.save()
        with self.assertRaises(ValueError):
            loops.read_runs(self.archive)

    def test_shared_response_changed(self):
        r = self.rows[4]
        r["output"] = "different"
        for i, row in enumerate(self.rows[4:]):
            if i:
                row["previous"] = self.rows[i + 3]["id"]
            row.pop("id")
            row["id"] = fingerprint(row)
        self.save()
        with self.assertRaisesRegex(ValueError, "Shared prefix"):
            loops.build(self.source, self.archive, self.root / "out")

    def test_family_assignments(self):
        plan = dict(tasks=dict(a="f", b="f"), families=dict(f="validation"))
        families = loops.family_map(["a", "b"], plan)
        self.assertEqual(families["a"], families["b"])
        with self.assertRaises(ValueError):
            loops.family_map(["a", "b", "c"], plan)
        with self.assertRaises(ValueError):
            loops.family_map(["a", "b"], dict(plan, families=dict(f="unknown")))

    def test_delta(self):
        data = loops.compare(dict(initial="0100", first="0001", alternate="0001", fallback="0000"))
        self.assertEqual(data["delta"]["first"], dict(K=0, D=-1, B=0, V=1))
        self.assertEqual(len(data["best"]), 3)
        self.assertEqual(loops.compare(dict(initial=None))["best"], [])

    def test_targets(self):
        row = self.rows[0]
        approve = dict(decision="approve", reviewer="r", version="1", note="n", score="0001")
        with self.assertRaises(ValueError):
            loops.target(row, approve)
        for d in ("grade_only", "reject"):
            self.assertIsNone(loops.target(row, dict(approve, decision=d)))
        correct = dict(approve, decision="correct", target="corrected")
        self.assertEqual(loops.target(row, correct), "corrected")
        for bad in [
            dict(correct, target=row["output"]),
            dict(approve, score="1112"),
            dict(correct, note=""),
            dict(correct, decision="auto"),
        ]:
            with self.assertRaises(ValueError):
                loops.target(row, bad)
        with self.assertRaises(ValueError):
            loops.target(dict(row, choices=["1", "0"]), correct)

    def test_preflight(self):
        base = self.root / "model"
        base.mkdir()
        (base / "config.json").write_text('{"model_type":"qwen3"}')
        (base / "weights.safetensors").write_text("fixture")
        rows = {
            f"creator/{s}.jsonl": [dict(messages=[dict(content=s), dict(content="prompt"), dict(content="target")])]
            for s in ("train", "validation")
        }
        loops.export(rows, self.root, {}, {})
        ds = self.root / "dataset"
        meta = json.loads((ds / "manifest.json").read_text())
        policy = dict(
            role="creator",
            data_rights=True,
            model_rights=True,
            budget_confirmed=True,
            heldout_test_reserved=True,
            manifest_sha256=fingerprint(meta),
            base_sha256=loops.base_digest(base),
            minimum_train=1,
            minimum_validation=1,
        )
        self.assertEqual(loops.preflight(ds, "creator", base, policy)["examples"], 2)
        for k, bad in [
            ("role", "critic"),
            ("data_rights", False),
            ("model_rights", False),
            ("budget_confirmed", False),
            ("heldout_test_reserved", False),
            ("manifest_sha256", "x"),
            ("base_sha256", "x"),
            ("minimum_train", 2),
            ("minimum_validation", 0),
        ]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                loops.preflight(ds, "creator", base, dict(policy, **{k: bad}))
        data = (ds / "creator/train.jsonl").read_bytes()
        (ds / "creator/validation.jsonl").write_bytes(data)
        with self.assertRaises(ValueError):
            loops.preflight(ds, "creator", base, policy)
        meta["files"]["creator/validation.jsonl"]["sha256"] = hashlib.sha256(data).hexdigest()
        (ds / "manifest.json").write_text(json.dumps(meta))
        with self.assertRaisesRegex(ValueError, "leaked prompt"):
            loops.preflight(ds, "creator", base, dict(policy, manifest_sha256=fingerprint(meta)))

    def test_scoped_memory(self):
        path = self.root / "memory"
        keys = [
            loops.memory_directory(path, *args)
            for args in [("p", "a" * 64, "01"), ("q", "a" * 64, "01"), ("p", "b" * 64, "01"), ("p", "a" * 64, "02")]
        ]
        self.assertEqual(len(set(keys)), 4)
        self.assertEqual(loops.memory_directory(path, "p", "a" * 64, "01"), keys[0])
        with self.assertRaises(ValueError):
            loops.memory_directory(path, "p", "bad", "01")
        path.chmod(0o755)
        with self.assertRaises(ValueError):
            loops.memory_directory(path, "p", "a" * 64, "01")

    def test_early_selection(self):
        for turn in (0, 1):
            self.case, self.rows = example("Question")
            self.rows = [r for r in self.rows if r["round"] <= turn]
            for p in loops.POLICIES:
                arm = self.case[p]
                arm["calls"] = arm["calls"][: 2 + turn]
                arm["artifacts"]["revisions"] = arm["artifacts"]["revisions"][:turn]
            self.save()
            self.case.pop("review")
            self.source.write_text(json.dumps([self.case]))
            result = loops.build(self.source, self.archive, self.root / f"early{turn}")
            self.assertEqual(result["path_entries"], 2 * (2 + turn))
            self.assertEqual(result["physical_calls"], 2 + turn)
            self.assertEqual(result["shared"], 2 + turn)
            self.assertIsNone(result["historical_upper_bound"])

    def test_hot_third_draft(self):
        r = self.rows[-1]
        opts = dict(r["settings"], third_temperature=0.8)
        r["settings"] = opts
        self.case["alternate"]["settings"]["creator"] = opts
        c = self.case["alternate"]["calls"][-1]
        with self.assertRaises(ValueError):
            loops.verify_call(r, c, self.case, "alternate")
        args = dict(limit=200, temperature=0.8, turn=2, thinking=0)
        c["request_sha256"] = fingerprint(["creator", r["messages"], None, args])
        loops.verify_call(r, c, self.case, "alternate")
