import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import refresh  # noqa: E402

OWNERS = """owners:
  rule:STD-01: {owner: Data Management Lead, basis: x}
  rule:B239-01: {owner: Data Management Lead, basis: y}
"""


class RefreshTest(unittest.TestCase):
    def test_only_rules_without_an_owner_entry_are_missing(self):
        self.assertEqual(refresh.missing_owners(["STD-01", "STD-02", "B239-01", "ART-01"], OWNERS),
                         ["STD-02", "ART-01"])

    def test_new_owner_lines_are_proposals_that_parse(self):
        import yaml
        lines = refresh.owner_lines(["ART-07", "SOP-23", "B239-30", "ODD-01"])
        found = yaml.safe_load("owners:\n" + "\n".join(lines))["owners"]
        self.assertEqual(set(found), {"rule:ART-07", "rule:SOP-23", "rule:B239-30", "rule:ODD-01"})
        self.assertTrue(all(v["owner"] == "Data Management Lead" for v in found.values()))
        self.assertIn("ART-003", found["rule:ART-07"]["basis"])

    def test_every_rule_of_both_registers_has_an_owner_now(self):
        text = refresh.OWNERS.read_text(encoding="utf-8")
        self.assertEqual(refresh.missing_owners(refresh.rule_ids(), text), [])

    def test_sync_output_is_reduced_to_what_was_loaded(self):
        out = "Container x Healthy\nAdded 0, changed 0 term(s).\nDrafts for review: 8 new, 0 reworded.\n"
        summary = refresh.sync_summary(out)
        self.assertEqual(len(summary), 2)
        self.assertFalse(refresh.nothing_new(summary))

    def test_a_sync_that_loaded_nothing_is_recognised(self):
        summary = refresh.sync_summary("Added 0, changed 0 term(s).\nDrafts for review: 0 new, 0 reworded.")
        self.assertTrue(refresh.nothing_new(summary))


if __name__ == "__main__":
    unittest.main()
