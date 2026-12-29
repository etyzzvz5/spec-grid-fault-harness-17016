"""Behavior only grading tests for the grid fault workspace."""

import copy
import unittest

from environment.app import dispatch, reserve, switching, telemetry, topology
from environment.seed_grid_data import build_feeders, build_network, golden_scenario


def readings_with_drift(drift_value=408.6, sensor="BUS-S10"):
    rows = []
    for index in range(9):
        rows.append({"sensor": "BUS-S%02d" % (index + 1),
                     "value": 400.0 + (0.12 if index % 2 else -0.1),
                     "predicted": 400.0, "weight": 1.0})
    rows.append({"sensor": sensor, "value": drift_value,
                 "predicted": 400.0, "weight": 1.0})
    return rows


class TelemetryTests(unittest.TestCase):
    def test_clean_readings_estimate_and_no_flags(self):
        rows = readings_with_drift()[:9]
        result = telemetry.estimate_bus_voltage(rows)
        self.assertAlmostEqual(result["estimate"], 400.0, delta=0.2)
        self.assertEqual(result["flagged"], [])
        self.assertEqual(result["used"], 9)

    def test_positive_drift_sensor_flagged(self):
        result = telemetry.estimate_bus_voltage(readings_with_drift())
        self.assertEqual(result["flagged"], ["BUS-S10"])
        self.assertEqual(result["used"], 9)

    def test_drift_kept_out_of_estimate(self):
        result = telemetry.estimate_bus_voltage(readings_with_drift())
        self.assertAlmostEqual(result["estimate"], 400.0, delta=0.3)

    def test_negative_drift_sensor_flagged(self):
        result = telemetry.estimate_bus_voltage(
            readings_with_drift(drift_value=391.5))
        self.assertEqual(result["flagged"], ["BUS-S10"])
        self.assertAlmostEqual(result["estimate"], 400.0, delta=0.3)

    def test_two_drifting_sensors_both_flagged(self):
        rows = readings_with_drift()
        rows.append({"sensor": "BUS-S11", "value": 392.0,
                     "predicted": 400.0, "weight": 1.0})
        result = telemetry.estimate_bus_voltage(rows)
        self.assertEqual(sorted(result["flagged"]),
                         ["BUS-S10", "BUS-S11"])
        self.assertAlmostEqual(result["estimate"], 400.0, delta=0.3)

    def test_small_residuals_not_flagged(self):
        rows = [{"sensor": "S%d" % i, "value": 400.0 + delta,
                 "predicted": 400.0, "weight": 1.0}
                for i, delta in enumerate(
                    [0.3, -0.25, 0.2, -0.3, 0.15, -0.1, 0.28, -0.22])]
        result = telemetry.estimate_bus_voltage(rows)
        self.assertEqual(result["flagged"], [])
        self.assertEqual(result["used"], 8)

    def test_residual_max_reported(self):
        result = telemetry.estimate_bus_voltage(readings_with_drift())
        self.assertGreaterEqual(result["residual_max"], 8.0)

    def test_empty_readings(self):
        result = telemetry.estimate_bus_voltage([])
        self.assertEqual(result["used"], 0)
        self.assertEqual(result["flagged"], [])

    def test_estimate_stable_when_drift_sensor_removed(self):
        with_drift = telemetry.estimate_bus_voltage(readings_with_drift())
        without = telemetry.estimate_bus_voltage(readings_with_drift()[:9])
        self.assertAlmostEqual(with_drift["estimate"],
                               without["estimate"], delta=0.2)

    def test_ramping_residual_is_drifting(self):
        series = [0.1 * i for i in range(12)]
        result = telemetry.detect_drift(series)
        self.assertTrue(result["drifting"])
        self.assertAlmostEqual(result["slope_per_step"], 0.1, delta=0.02)

    def test_negative_ramp_is_drifting(self):
        series = [-0.08 * i for i in range(12)]
        result = telemetry.detect_drift(series)
        self.assertTrue(result["drifting"])
        self.assertAlmostEqual(result["slope_per_step"], -0.08, delta=0.02)

    def test_flat_noise_not_drifting(self):
        series = [0.05, -0.04, 0.03, -0.05, 0.04, -0.03,
                  0.02, -0.02, 0.05, -0.04, 0.01, 0.0]
        result = telemetry.detect_drift(series)
        self.assertFalse(result["drifting"])
        self.assertAlmostEqual(result["slope_per_step"], 0.0, delta=0.02)

    def test_short_series_not_drifting(self):
        result = telemetry.detect_drift([0.4])
        self.assertFalse(result["drifting"])


def breaker(bid, feeder, reported, current, voltage):
    return {"id": bid, "feeder": feeder, "reported": reported,
            "current_a": current, "voltage_kv": voltage}


class TopologyTests(unittest.TestCase):
    def setUp(self):
        self.feeders = build_feeders()
        self.breakers = golden_scenario()["breakers"]

    def test_reported_closed_but_dead_is_open(self):
        states = topology.actual_breaker_states(self.breakers)
        self.assertEqual(states["BR-F05"], "open")

    def test_reported_open_but_carrying_current_is_closed(self):
        states = topology.actual_breaker_states(self.breakers)
        self.assertEqual(states["BR-F09"], "closed")

    def test_consistent_states_kept(self):
        states = topology.actual_breaker_states(self.breakers)
        self.assertEqual(states["BR-F02"], "closed")
        self.assertEqual(states["BR-F03"], "closed")

    def test_energized_without_load_stays_closed(self):
        rows = [breaker("BR-X", "F04", "closed", 0.0, 11.0)]
        self.assertEqual(topology.actual_breaker_states(rows)["BR-X"],
                         "closed")

    def test_mismatches_listed(self):
        self.assertEqual(sorted(topology.find_mismatches(self.breakers)),
                         ["BR-F05", "BR-F09"])

    def test_no_mismatch_when_consistent(self):
        rows = [breaker("BR-A", "F02", "closed", 90.0, 11.0),
                breaker("BR-B", "F04", "open", 0.0, 0.0)]
        self.assertEqual(topology.find_mismatches(rows), [])

    def test_isolation_covers_fault_subtree_only(self):
        scope = topology.isolation_scope(self.feeders, "F05",
                                         self.breakers)
        self.assertEqual(sorted(scope["isolated"]),
                         ["F05", "F09", "F12"])

    def test_isolation_keeps_healthy_feeders_energized(self):
        scope = topology.isolation_scope(self.feeders, "F05",
                                         self.breakers)
        for feeder in ("F01", "F02", "F03", "F04", "F06", "F08"):
            self.assertIn(feeder, scope["kept_energized"])
        self.assertNotIn("F09", scope["kept_energized"])

    def test_isolation_leaf_feeder(self):
        scope = topology.isolation_scope(self.feeders, "F12")
        self.assertEqual(scope["isolated"], ["F12"])
        self.assertEqual(len(scope["kept_energized"]), 11)

    def test_isolation_mid_tree(self):
        scope = topology.isolation_scope(self.feeders, "F02")
        self.assertEqual(sorted(scope["isolated"]),
                         ["F02", "F04", "F05", "F07", "F08", "F09",
                          "F11", "F12"])
        self.assertEqual(sorted(scope["kept_energized"]),
                         ["F01", "F03", "F06", "F10"])

    def test_boundary_breakers_named(self):
        scope = topology.isolation_scope(self.feeders, "F05",
                                         self.breakers)
        self.assertIn("BR-F05", scope["boundary_breakers"])
        self.assertNotIn("BR-F03", scope["boundary_breakers"])

    def test_restoration_parents_before_children(self):
        scope = topology.isolation_scope(self.feeders, "F02")
        order = topology.restoration_order(self.feeders,
                                           scope["isolated"])
        self.assertEqual(sorted(order), sorted(scope["isolated"]))
        position = {fid: i for i, fid in enumerate(order)}
        for feeder in self.feeders:
            if feeder["id"] in position and feeder["parent"] in position:
                self.assertLess(position[feeder["parent"]],
                                position[feeder["id"]])

    def test_restoration_critical_first_among_ready(self):
        scope = topology.isolation_scope(self.feeders, "F02")
        order = topology.restoration_order(self.feeders,
                                           scope["isolated"])
        self.assertLess(order.index("F08"), order.index("F05"))
        self.assertLess(order.index("F08"), order.index("F07"))


class SwitchingTests(unittest.TestCase):
    def plan(self, **overrides):
        args = dict(phase_a_deg=14.0, phase_b_deg=8.0,
                    freq_diff_hz=0.05, voltage_diff_pct=1.5,
                    critical_load_kw=180.0, battery_kw=260.0,
                    battery_kwh=130.0)
        args.update(overrides)
        return switching.plan_island_reconnect(**args)

    def test_phase_difference_wraps(self):
        self.assertAlmostEqual(switching.phase_difference(350, 10),
                               -20.0, delta=0.01)
        self.assertAlmostEqual(switching.phase_difference(10, 350),
                               20.0, delta=0.01)
        self.assertAlmostEqual(switching.phase_difference(190, 0),
                               -170.0, delta=0.01)

    def test_in_sync_close_approved_with_sequence(self):
        plan = self.plan()
        self.assertTrue(plan["approved"])
        self.assertGreaterEqual(len(plan["steps"]), 3)
        sync_at = [i for i, s in enumerate(plan["steps"])
                   if "sync" in s]
        close_at = [i for i, s in enumerate(plan["steps"])
                    if "close" in s]
        self.assertTrue(sync_at and close_at)
        self.assertLess(sync_at[0], close_at[0])

    def test_phase_out_of_sync_refused(self):
        plan = self.plan(phase_a_deg=42.0)
        self.assertFalse(plan["approved"])
        self.assertFalse(any("close" in s for s in plan["steps"]))

    def test_frequency_out_of_sync_refused(self):
        plan = self.plan(freq_diff_hz=0.5)
        self.assertFalse(plan["approved"])

    def test_voltage_out_of_sync_refused(self):
        plan = self.plan(voltage_diff_pct=9.0)
        self.assertFalse(plan["approved"])

    def test_sync_limits_boundary(self):
        self.assertTrue(self.plan(phase_a_deg=18.0)["approved"])
        self.assertFalse(self.plan(phase_a_deg=18.6)["approved"])
        self.assertTrue(self.plan(freq_diff_hz=0.2)["approved"])
        self.assertFalse(self.plan(freq_diff_hz=0.21)["approved"])
        self.assertTrue(self.plan(voltage_diff_pct=5.0)["approved"])
        self.assertFalse(self.plan(voltage_diff_pct=5.4)["approved"])

    def test_wrapped_phase_can_be_in_sync(self):
        plan = self.plan(phase_a_deg=356.0, phase_b_deg=2.0)
        self.assertTrue(plan["approved"])
        self.assertAlmostEqual(plan["phase_diff_deg"], -6.0, delta=0.01)

    def test_battery_carries_critical_load(self):
        plan = self.plan(phase_a_deg=42.0)
        self.assertTrue(plan["critical_supplied"])
        self.assertAlmostEqual(plan["ride_through_minutes"],
                               130.0 / 180.0 * 60.0, delta=0.5)

    def test_battery_power_shortfall_not_supplied(self):
        plan = self.plan(battery_kw=100.0, battery_kwh=900.0)
        self.assertFalse(plan["critical_supplied"])

    def test_battery_energy_shortfall_not_supplied(self):
        plan = self.plan(battery_kw=400.0, battery_kwh=10.0)
        self.assertFalse(plan["critical_supplied"])

    def test_zero_critical_load_supplied(self):
        plan = self.plan(critical_load_kw=0.0, battery_kw=0.0,
                         battery_kwh=0.0)
        self.assertTrue(plan["critical_supplied"])


class ReserveTests(unittest.TestCase):
    def setUp(self):
        self.errors = golden_scenario()["forecast_errors_mw"]

    def test_required_reserve_tracks_error_quantile(self):
        required = reserve.required_reserve_mw(self.errors, 40.0)
        self.assertGreaterEqual(required, 4.2)
        self.assertLessEqual(required, 5.3)

    def test_zero_errors_leave_small_margin(self):
        required = reserve.required_reserve_mw([0.0] * 20, 40.0)
        self.assertGreater(required, 0.3)
        self.assertLess(required, 1.1)

    def test_larger_errors_need_larger_reserve(self):
        small = reserve.required_reserve_mw(
            [e * 0.25 for e in self.errors], 40.0)
        large = reserve.required_reserve_mw(
            [e * 2.0 for e in self.errors], 40.0)
        self.assertLess(small, large)

    def test_higher_quantile_needs_at_least_as_much(self):
        low = reserve.required_reserve_mw(self.errors, 40.0,
                                          quantile=0.5)
        high = reserve.required_reserve_mw(self.errors, 40.0,
                                           quantile=0.95)
        self.assertLessEqual(low, high)

    def test_shortfall_alert_fires(self):
        status = reserve.reserve_status(2.0, self.errors, 40.0)
        self.assertTrue(status["alert"])
        self.assertAlmostEqual(
            status["shortfall_mw"],
            status["required_mw"] - 2.0, delta=0.01)
        self.assertLess(status["margin_pct"], 0.0)

    def test_ample_reserve_no_alert(self):
        status = reserve.reserve_status(10.0, self.errors, 40.0)
        self.assertFalse(status["alert"])
        self.assertEqual(status["shortfall_mw"], 0.0)
        self.assertGreater(status["margin_pct"], 0.0)

    def test_bias_detected(self):
        bias = reserve.forecast_bias(self.errors)
        self.assertAlmostEqual(bias, 1.215, delta=0.35)

    def test_adjusted_forecast_applies_bias(self):
        adjusted = reserve.adjusted_forecast(30.0, self.errors)
        self.assertAlmostEqual(adjusted, 31.215, delta=0.4)

    def test_negative_bias_lowers_forecast(self):
        errors = [-2.0, -1.6, -2.4, -1.8, -2.2]
        self.assertLess(reserve.adjusted_forecast(30.0, errors), 29.0)
        self.assertLess(reserve.forecast_bias(errors), -1.5)

    def test_no_errors_no_bias(self):
        self.assertEqual(reserve.forecast_bias([]), 0.0)
        self.assertAlmostEqual(
            reserve.adjusted_forecast(30.0, []), 30.0, delta=0.01)


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.scenario = golden_scenario()
        self.report = dispatch.run_fault_scenario(self.scenario)

    def test_golden_diagnosis_names_all_four_faults(self):
        self.assertEqual(
            sorted(self.report["diagnosis"]),
            ["breaker_telemetry_mismatch", "reconnect_out_of_sync",
             "reserve_shortfall", "telemetry_drift"])

    def test_golden_estimate_and_flags(self):
        self.assertEqual(self.report["flagged_sensors"], ["BUS-S10"])
        self.assertAlmostEqual(self.report["voltage_estimate"], 400.0,
                               delta=0.3)

    def test_golden_isolation_and_mismatches(self):
        self.assertEqual(sorted(self.report["breaker_mismatches"]),
                         ["BR-F05", "BR-F09"])
        self.assertEqual(sorted(self.report["isolated_feeders"]),
                         ["F05", "F09", "F12"])
        self.assertIn("F03", self.report["kept_energized"])

    def test_golden_switching_refused_reserve_alert(self):
        self.assertFalse(self.report["switching_approved"])
        self.assertTrue(self.report["reserve_alert"])
        self.assertGreater(self.report["reserve_required_mw"], 4.0)

    def test_golden_critical_load_not_interrupted(self):
        self.assertFalse(self.report["critical_interrupted"])
        self.assertGreaterEqual(self.report["recovery_minutes"], 40.0)
        self.assertLessEqual(self.report["recovery_minutes"], 50.0)

    def test_healthy_scenario_clean_report(self):
        scenario = copy.deepcopy(self.scenario)
        scenario["readings"] = scenario["readings"][:9]
        scenario["breakers"] = [
            breaker("BR-F02", "F02", "closed", 132.0, 11.0),
            breaker("BR-F05", "F05", "closed", 60.0, 11.0),
            breaker("BR-F03", "F03", "closed", 88.0, 11.1),
        ]
        scenario["phase_a_deg"] = 12.0
        scenario["available_reserve_mw"] = 10.0
        report = dispatch.run_fault_scenario(scenario)
        self.assertEqual(report["diagnosis"], [])
        self.assertTrue(report["switching_approved"])
        self.assertFalse(report["critical_interrupted"])
        self.assertLess(report["recovery_minutes"],
                        self.report["recovery_minutes"])

    def test_critical_feeder_fault_interrupts(self):
        scenario = copy.deepcopy(self.scenario)
        scenario["fault_feeder"] = "F03"
        report = dispatch.run_fault_scenario(scenario)
        self.assertTrue(report["critical_interrupted"])
        self.assertIn("F03", report["isolated_feeders"])

    def test_weak_battery_interrupts_critical(self):
        scenario = copy.deepcopy(self.scenario)
        scenario["battery_kw"] = 90.0
        report = dispatch.run_fault_scenario(scenario)
        self.assertTrue(report["critical_interrupted"])


class SeedTests(unittest.TestCase):
    def test_network_shape(self):
        network = build_network()
        self.assertEqual(len(network["feeders"]), 12)
        self.assertEqual(len(network["sensors"]), 240)
        self.assertEqual(len(network["hourly_load_mw"]), 72)

    def test_digest_reproducible(self):
        self.assertEqual(build_network()["digest"],
                         build_network()["digest"])

    def test_digest_seed_sensitive(self):
        self.assertNotEqual(build_network(417016)["digest"],
                            build_network(417017)["digest"])


if __name__ == "__main__":
    unittest.main()
