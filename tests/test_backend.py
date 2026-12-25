import os
import tempfile
import unittest
from datetime import datetime, timedelta
from statistics import pstdev

fd, path = tempfile.mkstemp()
os.close(fd)
os.environ["GRID_DB_PATH"] = path
os.environ["OPENROUTER_API_KEY"] = ""

from fastapi.testclient import TestClient

from backend.main import app
from backend.app.seed import seed_demo
from backend.app.services import authenticate, areas_summary, create_customer, csv_export, process_reading, range_start, request_reset, system_detail, systems_for_user, update_safety_limits
from backend.app.analytics import effective_limits_for_temperature, normalized_limits


class BackendFlowTest(unittest.TestCase):
    def setUp(self):
        seed_demo(force=True)
        self.admin = authenticate("admin@elpa.local", "admin123")["user"]
        self.client = authenticate("client@client.local", "client123")["user"]

    def test_seeded_users_and_systems(self):
        systems = systems_for_user(self.admin)
        self.assertGreaterEqual(len(systems), 5)
        self.assertEqual(systems[0]["id"], "SYS-HW-001")
        self.assertEqual(systems[1]["history_profile"], "Historically bad feeder")

    def test_safety_governor_critical_action(self):
        response = process_reading({"voltage": 230, "current": 5.2, "temperature": 43, "humidity": 60})
        self.assertEqual(response["action"], "SHED_ALL")
        self.assertEqual(response["decision_source"], "safety_governor")
        self.assertGreaterEqual(response["ai"]["risk_score"], 0.5)

    def test_hot_ambient_derates_current_limit(self):
        limits = normalized_limits({"current_max": 4.5})
        cool_limits = effective_limits_for_temperature(limits, 25)
        hot_limits = effective_limits_for_temperature(limits, 40)
        self.assertEqual(cool_limits["current_max"], 4.5)
        self.assertLess(hot_limits["current_max"], 4.5)

        response = process_reading({"voltage": 230, "current": 3.8, "temperature": 40, "humidity": 60})
        self.assertEqual(response["action"], "SHED_P3")
        self.assertLess(response["effective_limits"]["current_max"], response["safety_limits"]["current_max"])
        self.assertIn("at 40.0C", response["reason"])

    def test_warning_action_and_detail_merge(self):
        response = process_reading({"voltage": 170, "current": 2.0, "temperature": 25, "humidity": 60})
        self.assertEqual(response["action"], "SHED_P3")
        detail = system_detail("SYS-HW-001", self.client, "daily")
        self.assertTrue(any(r["source"] == "live" for r in detail["readings"]))
        self.assertTrue(detail["insights"])
        self.assertEqual(detail["safety_limits"]["voltage_min"], 180.0)

    def test_safety_limits_can_be_changed_per_system(self):
        update_safety_limits("SYS-HW-001", self.client, {"voltage_min": 180, "voltage_max": 260, "current_max": 6.0, "temperature_max": 40})
        response = process_reading({"voltage": 230, "current": 5.2, "temperature": 25, "humidity": 60})
        self.assertEqual(response["action"], "NONE")
        self.assertEqual(response["safety_limits"]["current_max"], 6.0)
        self.assertEqual(response["effective_limits"]["current_max"], 6.0)

    def test_mock_systems_project_physical_live_reading(self):
        process_reading({"voltage": 170, "current": 2.0, "temperature": 25, "humidity": 60})
        systems = systems_for_user(self.admin)
        hardware = next(system for system in systems if system["id"] == "SYS-HW-001")
        mock = next(system for system in systems if system["id"] == "SYS-MOCK-304")

        self.assertEqual(hardware["latest_reading"]["source"], "live")
        self.assertEqual(mock["latest_reading"]["source"], "live_mirror")
        self.assertEqual(mock["latest_reading"]["voltage"], hardware["latest_reading"]["voltage"])
        self.assertEqual(mock["latest_reading"]["source_system_id"], "SYS-HW-001")

        detail = system_detail("SYS-MOCK-304", self.admin, "daily")
        self.assertEqual(detail["live_reading"]["source"], "live_mirror")
        self.assertTrue(detail["readings"])
        self.assertTrue(all(row["source"] == "scenario" for row in detail["readings"]))

    def test_mock_histories_have_visible_presentation_variation(self):
        bad = system_detail("SYS-MOCK-102", self.admin, "monthly")
        healthy = system_detail("SYS-MOCK-304", self.admin, "monthly")
        bad_voltage_spread = pstdev([row["voltage"] for row in bad["readings"]])
        healthy_voltage_spread = pstdev([row["voltage"] for row in healthy["readings"]])

        self.assertGreater(bad_voltage_spread, 20)
        self.assertGreater(bad["summary"]["warning_count"] + bad["summary"]["critical_count"], 100)
        self.assertLess(healthy_voltage_spread, bad_voltage_spread)
        self.assertEqual(healthy["summary"]["critical_count"], 0)

    def test_summary_voltage_fluctuation_tracks_selected_range(self):
        daily = system_detail("SYS-MOCK-102", self.admin, "daily")
        last_ten = system_detail("SYS-MOCK-102", self.admin, "last_10_minutes")
        expected_daily = round(pstdev([row["voltage"] for row in daily["readings"]]), 3)

        self.assertEqual(daily["summary"]["voltage_fluctuation"], expected_daily)
        self.assertGreater(daily["summary"]["voltage_fluctuation"], last_ten["summary"]["voltage_fluctuation"])

    def test_area_summary_and_csv_export(self):
        areas = areas_summary(self.admin, "weekly")
        self.assertGreaterEqual(len(areas), 3)
        csv_text = csv_export("SYS-HW-001", self.client, "daily")
        self.assertIn("timestamp,voltage,current", csv_text)

    def test_last_ten_minutes_range_filters_recent_readings(self):
        detail = system_detail("SYS-HW-001", self.client, "last_10_minutes")
        start = datetime.fromisoformat(range_start("last_10_minutes"))
        self.assertTrue(detail["readings"])
        self.assertTrue(all(datetime.fromisoformat(row["timestamp"]) >= start for row in detail["readings"]))
        self.assertLessEqual(len(detail["readings"]), 2)

    def test_year_to_date_range_starts_at_january_first(self):
        start = datetime.fromisoformat(range_start("year_to_date"))
        now = datetime.utcnow()
        self.assertEqual(start, datetime(now.year, 1, 1))

        detail = system_detail("SYS-HW-001", self.client, "year_to_date")
        self.assertEqual(detail["range"], "year_to_date")
        self.assertTrue(all(datetime.fromisoformat(row["timestamp"]) >= start for row in detail["readings"]))

    def test_existing_day_ranges_keep_expected_windows(self):
        now = datetime.utcnow()
        expected = {"daily": timedelta(days=1), "weekly": timedelta(days=7), "monthly": timedelta(days=30)}
        for name, duration in expected.items():
            with self.subTest(range=name):
                start = datetime.fromisoformat(range_start(name))
                self.assertAlmostEqual((now - start).total_seconds(), duration.total_seconds(), delta=5)

    def test_latch_reset_requires_auth_and_system_access(self):
        create_customer(
            "Other Utility",
            "Other Contact",
            "+251900000000",
            "other@other.local",
            "other123",
            [{"system_id": "SYS-OTHER-999", "name": "Other Grid", "latitude": 9.0, "longitude": 38.7}],
        )
        client = TestClient(app)
        unauth = client.get("/systems/SYS-HW-001/latch")
        self.assertEqual(unauth.status_code, 401)

        client_auth = authenticate("client@client.local", "client123")["access_token"]
        headers = {"Authorization": f"Bearer {client_auth}"}
        forbidden = client.get("/systems/SYS-OTHER-999/latch", headers=headers)
        self.assertEqual(forbidden.status_code, 403)

        allowed = client.get("/systems/SYS-HW-001/latch", headers=headers)
        self.assertEqual(allowed.status_code, 200)
        reset_forbidden = client.post("/systems/SYS-OTHER-999/reset", headers=headers)
        self.assertEqual(reset_forbidden.status_code, 403)
        reset_allowed = client.post("/systems/SYS-HW-001/reset", headers=headers)
        self.assertEqual(reset_allowed.status_code, 200)

    def test_password_reset_hides_token_unless_demo_mode(self):
        prev = os.environ.pop("GRID_DEMO_MODE", None)
        try:
            hidden = request_reset("client@client.local")
            self.assertNotIn("reset_token", hidden)
            os.environ["GRID_DEMO_MODE"] = "1"
            demo = request_reset("client@client.local")
            self.assertIn("reset_token", demo)
        finally:
            os.environ.pop("GRID_DEMO_MODE", None)
            if prev is not None:
                os.environ["GRID_DEMO_MODE"] = prev


if __name__ == "__main__":
    unittest.main()
