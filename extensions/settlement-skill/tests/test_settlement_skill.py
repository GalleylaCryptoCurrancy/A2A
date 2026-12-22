import json
import pathlib
import sys
import unittest
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "reference"))
from validate import (  # noqa: E402
    check_transition,
    validate_agent_card_extension,
    validate_offer,
    validate_task_metadata,
)

def load(name):
    return json.loads((ROOT / "examples" / name).read_text())

class TestExamples(unittest.TestCase):
    def test_agent_card_example_valid(self):
        self.assertEqual(validate_agent_card_extension(load("agent-card-extension.json")), [])

    def test_task_metadata_example_valid(self):
        self.assertEqual(validate_task_metadata(load("task-metadata.json")), [])

class TestOfferRules(unittest.TestCase):
    def base(self):
        return load("agent-card-extension.json")["params"]["skills"][0]

    def test_float_price_rejected(self):
        offer = self.base(); offer["price"]["amount"] = 5.0
        self.assertTrue(validate_offer(offer))

    def test_non_caip2_chain_rejected(self):
        offer = self.base(); offer["rails"][0]["chain"] = "base"
        self.assertTrue(validate_offer(offer))

    def test_short_window_rejected(self):
        offer = self.base(); offer["attestWindowSeconds"] = 30
        self.assertTrue(validate_offer(offer))

class TestStateMachine(unittest.TestCase):
    def meta(self):
        return load("task-metadata.json")

    def test_happy_path(self):
        meta = {"dealId": "d", "skillId": "s", "state": "offered"}
        for nxt in ["funded"]:
            self.assertIsNone(check_transition(meta, nxt)); meta["state"] = nxt
        meta.update(state="delivered", contentSha256="a" * 64,
                    attestDeadline="2026-12-23T00:00:00Z")
        self.assertIsNone(check_transition(meta, "attested", attested_sha256="a" * 64))
        meta["state"] = "attested"
        self.assertIsNone(check_transition(meta, "released"))

    def test_illegal_jump_rejected(self):
        self.assertIsNotNone(check_transition(self.meta(), "released"))

    def test_hash_mismatch_rejected(self):
        self.assertIsNotNone(check_transition(self.meta(), "attested", attested_sha256="b" * 64))

    def test_early_refund_rejected_late_refund_ok(self):
        meta = self.meta()
        early = datetime(2026, 12, 22, tzinfo=timezone.utc)
        late = datetime(2026, 12, 24, tzinfo=timezone.utc)
        self.assertIsNotNone(check_transition(meta, "refunded", now=early))
        self.assertIsNone(check_transition(meta, "refunded", now=late))

    def test_delivered_requires_hash(self):
        meta = self.meta(); del meta["contentSha256"]
        self.assertTrue(validate_task_metadata(meta))

if __name__ == "__main__":
    unittest.main()
