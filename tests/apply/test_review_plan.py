"""Tests for the reviewed report comparison and the output file checks."""

import tempfile
import unittest
from pathlib import Path

from cmangos_expansion_transfer.apply.review_plan import read_reviewed_report, require_reviewed_report
from cmangos_expansion_transfer.errors import ConfigError, ValidationError
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan import CharacterPlan, TargetAccount, write_report_file
from cmangos_expansion_transfer.plan.decisions import PlanDecisions
from cmangos_expansion_transfer.plan.character import CharacterSummary
from cmangos_expansion_transfer.plan.report import render_report

SUMMARY = CharacterSummary(guid=189, name="Roshkosh", account=26, level=60, race=7, class_id=4, online=False)
ACCOUNT = TargetAccount(account_id=3, username="admin")


def make_plan() -> CharacterPlan:
    return CharacterPlan(
        character=SUMMARY,
        source_expansion=Expansion.TBC,
        target_expansion=Expansion.CLASSIC,
        account=ACCOUNT,
        decisions=PlanDecisions(),
    )


class ReadReviewedReportTest(unittest.TestCase):
    def test_the_report_bytes_are_returned(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "plan.md"
            report_path.write_bytes(b"# plan\n")
            self.assertEqual(read_reviewed_report(report_path), b"# plan\n")

    def test_a_missing_report_is_a_config_error(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "plan.md"
            with self.assertRaises(ConfigError) as caught:
                read_reviewed_report(report_path)
            self.assertIn("reviewed report does not exist", str(caught.exception))


class ReviewedReportTest(unittest.TestCase):
    def test_a_matching_report_passes(self):
        plan = make_plan()
        report_path = Path("plan.md")
        require_reviewed_report(plan, report_path, render_report(plan).encode("utf-8"))

    def test_a_report_written_by_plan_passes_the_check(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = make_plan()
            report_path = Path(directory) / "plan.md"
            write_report_file(report_path, render_report(plan))
            require_reviewed_report(plan, report_path, read_reviewed_report(report_path))

    def test_one_changed_byte_is_refused(self):
        plan = make_plan()
        report_path = Path("plan.md")
        reviewed_bytes = render_report(plan).encode("utf-8") + b"\n"
        with self.assertRaises(ValidationError) as caught:
            require_reviewed_report(plan, report_path, reviewed_bytes)
        self.assertIn("plan.md", str(caught.exception))
        self.assertIn("does not match the reviewed report", str(caught.exception))
