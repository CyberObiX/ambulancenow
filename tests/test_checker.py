"""Tests for AmbulanceNow."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from checker import (  # noqa: E402
    DEMO_AMBULANCES,
    DEMO_AREAS,
    DEMO_AVG_SPEED_KMH,
    EQUIPMENT_LEVELS,
    FIRST_AID_GUIDANCE,
    eta_minutes,
    normalise_area,
    normalise_equipment,
    score_ambulance,
    search_ambulances,
    verdict_for,
)

HERE = Path(__file__).parent.parent

ALLOWED_AREAS = {"Keffi", "Abuja", "Lafia", "Makurdi", "Nasarawa"}


class TestEquipmentNormalisation(unittest.TestCase):
    def test_canonical_levels_accepted(self):
        for key in ("basic", "advanced"):
            self.assertEqual(normalise_equipment(key), key)

    def test_aliases_accepted(self):
        self.assertEqual(normalise_equipment("BLS"), "basic")
        self.assertEqual(normalise_equipment("ALS"), "advanced")
        self.assertEqual(normalise_equipment("Basic Life Support"),
                         "basic")
        self.assertEqual(normalise_equipment("Advanced Life Support"),
                         "advanced")

    def test_any_means_no_filter(self):
        for value in ("any", "either", "", None):
            self.assertIsNone(normalise_equipment(value))

    def test_invalid_equipment_raises(self):
        for bad in ("maternity", "VIP", "intensive"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalise_equipment(bad)


class TestAreaNormalisation(unittest.TestCase):
    def test_canonical_areas_accepted(self):
        for area in DEMO_AREAS:
            self.assertEqual(normalise_area(area), area)

    def test_case_insensitive(self):
        self.assertEqual(normalise_area("keffi"), "Keffi")
        self.assertEqual(normalise_area("  ABUJA  "), "Abuja")

    def test_any_means_no_filter(self):
        for value in ("any", "anywhere", "all", "", None):
            self.assertIsNone(normalise_area(value))

    def test_invalid_area_raises(self):
        for bad in ("Lagos", "Kano", "Nowhere"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalise_area(bad)


class TestDemoData(unittest.TestCase):
    def test_demo_list_has_ten_ambulances(self):
        self.assertEqual(len(DEMO_AMBULANCES), 10)

    def test_every_demo_unit_is_labelled_demo(self):
        for unit in DEMO_AMBULANCES:
            with self.subTest(unit=unit.unit):
                self.assertIn("(DEMO)", unit.name)
                self.assertIn("(DEMO)", unit.base)

    def test_demo_areas_are_plausible_nigerian_towns(self):
        for unit in DEMO_AMBULANCES:
            with self.subTest(unit=unit.unit):
                self.assertIn(unit.area, ALLOWED_AREAS)

    def test_demo_statuses_and_equipment_are_valid(self):
        for unit in DEMO_AMBULANCES:
            with self.subTest(unit=unit.unit):
                self.assertIn(unit.status,
                              ("available", "on call", "off duty"))
                self.assertIn(unit.equipment, EQUIPMENT_LEVELS)
                self.assertGreaterEqual(unit.distance_km, 0)

    def test_demo_data_has_varied_statuses(self):
        statuses = {u.status for u in DEMO_AMBULANCES}
        self.assertEqual(statuses,
                         {"available", "on call", "off duty"})

    def test_demo_data_has_both_equipment_levels(self):
        levels = {u.equipment for u in DEMO_AMBULANCES}
        self.assertEqual(levels, {"basic", "advanced"})

    def test_demo_unit_codes_are_unique(self):
        codes = [u.unit for u in DEMO_AMBULANCES]
        self.assertEqual(len(codes), len(set(codes)))


class TestEta(unittest.TestCase):
    def test_eta_uses_demo_speed_and_delay(self):
        # 3 km at 45 km/h = 4 min travel + 3 min dispatch = 7 min.
        self.assertEqual(eta_minutes(3), 7)
        # 45 km at 45 km/h = 60 min travel + 3 min dispatch = 63 min.
        self.assertEqual(eta_minutes(45), 63)
        # 0 km is just the 3-minute dispatch delay.
        self.assertEqual(eta_minutes(0), 3)

    def test_eta_grows_with_distance(self):
        self.assertLess(eta_minutes(3), eta_minutes(6))
        self.assertLess(eta_minutes(6), eta_minutes(32))

    def test_demo_speed_is_positive(self):
        self.assertGreater(DEMO_AVG_SPEED_KMH, 0)


class TestVerdicts(unittest.TestCase):
    def test_available_when_free(self):
        verdict, _reason = verdict_for(DEMO_AMBULANCES[0])
        self.assertEqual(verdict, "AVAILABLE")

    def test_on_call_when_busy(self):
        verdict, _reason = verdict_for(DEMO_AMBULANCES[2])
        self.assertEqual(verdict, "ON CALL")

    def test_off_duty_when_not_in_service(self):
        verdict, _reason = verdict_for(DEMO_AMBULANCES[5])
        self.assertEqual(verdict, "OFF DUTY")


class TestSearchFilters(unittest.TestCase):
    def test_keffi_search_within_20km(self):
        result = search_ambulances("Keffi", None, 20)
        units = [r.ambulance.unit for r in result.results]
        self.assertEqual(units, ["AMB-01", "AMB-02", "AMB-03"])
        self.assertEqual(result.excluded_other_area, 7)
        self.assertEqual(result.excluded_out_of_range, 0)

    def test_distance_filter_excludes_far_units(self):
        result = search_ambulances(None, None, 10)
        self.assertTrue(all(r.ambulance.distance_km <= 10
                            for r in result.results))
        self.assertEqual(result.total_in_range, 2)
        self.assertEqual(result.excluded_out_of_range, 8)

    def test_area_filter_excludes_other_areas(self):
        result = search_ambulances("Abuja", None, 200)
        units = [r.ambulance.unit for r in result.results]
        self.assertEqual(units, ["AMB-04", "AMB-05", "AMB-06"])
        self.assertEqual(result.excluded_other_area, 7)

    def test_equipment_filter_keeps_only_advanced(self):
        result = search_ambulances(None, "advanced", 200)
        units = [r.ambulance.unit for r in result.results]
        self.assertEqual(units,
                         ["AMB-01", "AMB-04", "AMB-09", "AMB-03",
                          "AMB-06"])
        self.assertEqual(result.excluded_other_equipment, 5)

    def test_available_only_lists_available_units(self):
        result = search_ambulances(None, None, 50, available_only=True)
        units = [r.ambulance.unit for r in result.results]
        self.assertEqual(units, ["AMB-01", "AMB-02", "AMB-04",
                                 "AMB-05"])
        self.assertEqual(result.unavailable_in_range, 3)

    def test_zero_distance_matches_nothing(self):
        result = search_ambulances(None, None, 0)
        self.assertEqual(result.results, [])
        self.assertEqual(result.total_in_range, 0)
        self.assertEqual(result.excluded_out_of_range, 10)

    def test_negative_distance_raises(self):
        with self.assertRaises(ValueError):
            search_ambulances(None, None, -5)

    def test_invalid_area_raises(self):
        with self.assertRaises(ValueError):
            search_ambulances("Lagos", None, 20)

    def test_invalid_equipment_raises(self):
        with self.assertRaises(ValueError):
            search_ambulances(None, "intensive", 20)


class TestRanking(unittest.TestCase):
    def test_available_units_rank_before_on_call_and_off_duty(self):
        result = search_ambulances(None, None, 200)
        verdicts = [r.verdict for r in result.results]
        self.assertEqual(verdicts, [
            "AVAILABLE", "AVAILABLE", "AVAILABLE", "AVAILABLE",
            "AVAILABLE", "AVAILABLE", "ON CALL", "ON CALL",
            "OFF DUTY", "OFF DUTY",
        ])

    def test_full_ranking_order(self):
        result = search_ambulances(None, None, 200)
        units = [r.ambulance.unit for r in result.results]
        self.assertEqual(units, [
            "AMB-01", "AMB-02", "AMB-04", "AMB-05", "AMB-07",
            "AMB-09", "AMB-03", "AMB-08", "AMB-10", "AMB-06",
        ])

    def test_scores_descend_in_rank_order(self):
        result = search_ambulances(None, None, 200)
        scores = [r.score for r in result.results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_score_formula(self):
        # AMB-01: available 1000 - 3 km + 10 advanced = 1007.
        self.assertEqual(score_ambulance(DEMO_AMBULANCES[0]), 1007)
        # AMB-02: available 1000 - 6 km + 0 basic = 994.
        self.assertEqual(score_ambulance(DEMO_AMBULANCES[1]), 994)
        # AMB-03: on call 0 - 11 km + 10 advanced = -1.
        self.assertEqual(score_ambulance(DEMO_AMBULANCES[2]), -1)
        # AMB-06: off duty -1000 - 48 km + 10 advanced = -1038.
        self.assertEqual(score_ambulance(DEMO_AMBULANCES[5]), -1038)

    def test_example_search_keffi_advanced_within_20km(self):
        result = search_ambulances("Keffi", "advanced", 20)
        available = [r.ambulance.unit for r in result.available]
        self.assertEqual(available, ["AMB-01"])
        self.assertEqual(result.results[-1].verdict, "ON CALL")


class TestDispatch(unittest.TestCase):
    def test_dispatch_picks_nearest_available_unit(self):
        result = search_ambulances("Keffi", "advanced", 20)
        dispatch = result.dispatch
        self.assertIsNotNone(dispatch)
        self.assertEqual(dispatch.unit.unit, "AMB-01")
        self.assertEqual(dispatch.eta_minutes, 7)
        self.assertIn("AMB-01", dispatch.headline)
        self.assertIn("7 minutes", dispatch.headline)

    def test_dispatch_first_aid_guidance_is_present(self):
        result = search_ambulances("Keffi", "advanced", 20)
        self.assertEqual(result.dispatch.first_aid, FIRST_AID_GUIDANCE)
        self.assertGreaterEqual(len(FIRST_AID_GUIDANCE), 5)
        self.assertTrue(any("bleeding" in tip.lower()
                            for tip in FIRST_AID_GUIDANCE))

    def test_dispatch_none_when_no_unit_available(self):
        # Nasarawa has only AMB-10, which is off duty.
        result = search_ambulances("Nasarawa", None, 200)
        self.assertEqual(result.available, [])
        self.assertIsNone(result.dispatch.unit)
        self.assertIsNone(result.dispatch.eta_minutes)
        self.assertIn("No DEMO ambulance is available",
                      result.dispatch.headline)

    def test_dispatch_eta_matches_result_eta(self):
        result = search_ambulances(None, None, 200)
        best = result.available[0]
        self.assertEqual(result.dispatch.eta_minutes,
                         best.eta_minutes)


class TestCliSmoke(unittest.TestCase):
    def test_cli_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Rapid Response One (DEMO)", result.stdout)
        self.assertIn("AVAILABLE", result.stdout)
        self.assertIn("DEMO data", result.stdout)
        self.assertIn("DISPATCH", result.stdout)
        self.assertIn("AMB-01", result.stdout)

    def test_cli_example_json_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example", "--json"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertTrue(data["demo"])
        self.assertEqual(data["area"], "Keffi")
        self.assertEqual(data["equipment"], "advanced")
        self.assertEqual(data["available_count"], 1)
        self.assertEqual(data["dispatch"]["unit"], "AMB-01")
        self.assertEqual(data["dispatch"]["eta_minutes"], 7)
        self.assertTrue(all(r["demo"] for r in data["results"]))

    def test_cli_direct_flags_run(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--area", "Abuja", "--distance", "50"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Guardian Four (DEMO)", result.stdout)
        self.assertIn("Abuja", result.stdout)

    def test_cli_available_only_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--area", "Keffi", "--distance", "20",
             "--available-only"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("AMB-01", result.stdout)
        self.assertNotIn("AMB-03", result.stdout)

    def test_cli_invalid_area_fails(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--area", "Lagos"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_cli_invalid_equipment_fails(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--equipment", "intensive"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
