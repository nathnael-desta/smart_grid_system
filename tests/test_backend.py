import os
import tempfile
import unittest

fd, path = tempfile.mkstemp()
os.close(fd)
os.environ["GRID_DB_PATH"] = path

from backend.app.seed import seed_demo
from backend.app.services import authenticate, areas_summary, csv_export, process_reading, system_detail, systems_for_user


class BackendFlowTest(unittest.TestCase):
    def setUp(self):
        seed_demo(force=True)
        self.admin = authenticate("admin@elpa.local", "admin123")["user"]
        self.client = authenticate("client@company.local", "client123")["user"]

    def test_seeded_users_and_systems(self):
        systems = systems_for_user(self.admin)
        self.assertGreaterEqual(len(systems), 5)
        self.assertEqual(systems[0]["id"], "SYS-HW-001")

    def test_safety_governor_critical_action(self):
        response = process_reading({"voltage": 230, "current": 5.2, "temperature": 43, "humidity": 60})
        self.assertEqual(response["action"], "SHED_ALL")
        self.assertEqual(response["decision_source"], "safety_governor")
        self.assertGreaterEqual(response["ai"]["risk_score"], 0.5)

    def test_warning_action_and_detail_merge(self):
        response = process_reading({"voltage": 170, "current": 2.0, "temperature": 25, "humidity": 60})
        self.assertEqual(response["action"], "SHED_P3")
        detail = system_detail("SYS-HW-001", self.client, "daily")
        self.assertTrue(any(r["source"] == "live" for r in detail["readings"]))
        self.assertTrue(detail["insights"])

    def test_area_summary_and_csv_export(self):
        areas = areas_summary(self.admin, "weekly")
        self.assertGreaterEqual(len(areas), 3)
        csv_text = csv_export("SYS-HW-001", self.client, "daily")
        self.assertIn("timestamp,voltage,current", csv_text)


if __name__ == "__main__":
    unittest.main()
