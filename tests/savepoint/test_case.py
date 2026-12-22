import json
import unittest
from pathlib import Path

from check import check, missing


class Savepoint(unittest.TestCase):
    def test_recorded_boundaries(self):
        for group in ("control", "savepoint"):
            data = json.loads(Path(__file__).with_name(group + ".json").read_text())
            self.assertEqual(check(data), {"IN": 0, "OUT": 0})
            for key in (3, 5):
                mutated = [x for x in data["OUT"] if x != key]
                self.assertEqual(missing(mutated), [key])
                with self.assertRaises(ValueError):
                    check(dict(data, OUT=mutated))
            for field in ("IN", "OUT", "target", "source"):
                with self.assertRaises(ValueError):
                    check({**data, field: [3, 4, 5, 99]})
            for change in (
                {"durable": "00000000:00000000:0000"},
                {"marker": ""},
                {"state": "stopped"},
            ):
                with self.assertRaises(ValueError):
                    check({**data, **change})
            self.assertEqual(check(dict(data, OUT=[3, 3, 5, 99]))["OUT"], 1)


class Recovery(unittest.TestCase):
    def test_delivery_order_and_recovery(self):
        for case, order in [("h1", [2, 1, 99]), ("h3", [6, 6, 7, 99])]:
            sample = json.loads(
                Path(__file__).with_name(f"sdl7_{case}-live.json").read_text()
            )
            for phase in ("IN", "OUT"):
                self.assertEqual(sample[phase], order)
            self.assertEqual(sample["source"], sorted(set(order)))
            self.assertEqual(sample["target"], sample["source"])
            self.assertGreaterEqual(sample["durable"], sample["marker"])
            self.assertEqual(sample["state"], "running/CDC")
