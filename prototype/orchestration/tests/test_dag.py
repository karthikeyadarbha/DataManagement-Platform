import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
os.environ["AIRFLOW_HOME"] = tempfile.mkdtemp()
os.environ["AIRFLOW__CORE__LOAD_EXAMPLES"] = "False"
os.environ["RULES_FLOW_TIMEZONE"] = "Asia/Kolkata"
os.environ.pop("RULES_FLOW_SCHEDULE", None)

from airflow.dag_processing.dagbag import DagBag  # noqa: E402

SOURCE = (HERE / "dags" / "rules_change_flow.py").read_text(encoding="utf-8")


class RulesChangeFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bag = DagBag(dag_folder=str(HERE / "dags"))
        cls.dag = cls.bag.dags.get("rules_change_flow")

    def test_the_dag_loads_without_errors(self):
        self.assertEqual(self.bag.import_errors, {})
        self.assertIsNotNone(self.dag)

    def test_the_steps_run_in_order(self):
        order = ["detect_changes", "notify_stewards", "wait_for_check", "refresh"]
        self.assertEqual(sorted(self.dag.task_ids), sorted(order))
        for before, after in zip(order, order[1:]):
            self.assertIn(after, self.dag.get_task(before).downstream_task_ids)

    def test_only_one_run_at_a_time_and_no_catch_up(self):
        self.assertEqual(self.dag.max_active_runs, 1)
        self.assertFalse(self.dag.catchup)

    def test_it_runs_daily_not_hourly(self):
        self.assertEqual(self.dag.timetable.expression, "0 7 * * *")

    def test_the_schedule_is_read_in_the_configured_time_zone(self):
        self.assertEqual(self.dag.timezone.name, "Asia/Kolkata")
        self.assertEqual(self.dag.timetable.expression, "0 7 * * *")

    def test_the_wait_is_a_rescheduling_sensor_with_a_limit(self):
        sensor = self.dag.get_task("wait_for_check")
        self.assertEqual(sensor.mode, "reschedule")
        self.assertEqual(sensor.timeout, 7 * 24 * 3600)

    def test_airflow_never_records_a_change_as_checked_or_skips_the_stop(self):
        self.assertNotIn("--accept", SOURCE)
        self.assertNotIn("--ignore-changes", SOURCE)
        self.assertNotIn("approve", SOURCE.lower().replace("approval", "").replace("approves", ""))


if __name__ == "__main__":
    unittest.main()
