"""Independent acceptance checks for the offline intent study.

Run from the repository root with Python 3.9+ and Git:
    python3 -B research/aol/test_acceptance.py

This suite confirms display semantics and checks that the research branch has
not edited any files from the official v1.0 tree. It does not exercise actual
vehicle interfaces, actuator commands or automotive safety firmware.
"""
import ast
from dataclasses import fields, replace
from itertools import product
from pathlib import Path
import subprocess
import unittest

from intent_preview import (
    LateralDisplay, Preview, Sample, SpeedDisplay, SpeedPreference,
    choose_preference, observe,
)

BASE = "8773a6b3f7a92479638e2e97829a10d067f61e27"
ROOT = Path(__file__).resolve().parents[2]
RESEARCH_PREFIX = "research/aol/"


def git(*args):
    return subprocess.check_output(
        ["git", "-C", str(ROOT), *args], text=True,
    )


def trace(*samples, preference=SpeedPreference.STOCK):
    state = Preview(preference=preference)
    result = []
    for sample in samples:
        state = observe(state, sample)
        result.append(state)
    return result


class ProductAcceptanceTests(unittest.TestCase):
    def test_main_and_stock_acc_status_are_distinct(self):
        states = trace(
            Sample(), Sample(main=True),
            Sample(main=True, stock_acc_reported_engaged=True),
            Sample(main=True), Sample(),
        )
        self.assertEqual([s.selected for s in states],
                         [False, True, True, True, False])
        self.assertEqual([s.lateral for s in states], [
            LateralDisplay.OFF, LateralDisplay.REQUESTED,
            LateralDisplay.REQUESTED, LateralDisplay.REQUESTED,
            LateralDisplay.OFF,
        ])
        self.assertEqual([s.speed for s in states], [
            SpeedDisplay.MANUAL, SpeedDisplay.MANUAL, SpeedDisplay.STOCK_ACC,
            SpeedDisplay.MANUAL, SpeedDisplay.MANUAL,
        ])

    def test_pedals_do_not_erase_selected_intent_or_show_active_steering(self):
        for pedal in ("brake", "accelerator"):
            with self.subTest(pedal=pedal):
                before, during, after = trace(
                    Sample(main=True, stock_acc_reported_engaged=True),
                    Sample(main=True, **{pedal: True}),
                    Sample(main=True),
                )
                self.assertTrue(before.selected and during.selected and after.selected)
                expected = LateralDisplay.SUSPENDED if pedal == "brake" else LateralDisplay.REQUESTED
                self.assertEqual(during.lateral, expected)
                self.assertEqual(after.lateral, expected)
                self.assertEqual(during.speed, SpeedDisplay.OVERRIDE)
                self.assertEqual(after.speed, SpeedDisplay.MANUAL)

    def test_cancel_clears_selection_while_steering_disengage_suspends(self):
        for interruption in ("cancel", "steering_disengage"):
            with self.subTest(interruption=interruption):
                states = trace(
                    Sample(main=True),
                    Sample(main=True, **{interruption: True}),
                    Sample(main=True, stock_acc_reported_engaged=True),
                )
                if interruption == "cancel":
                    self.assertTrue(all(s.cancelled and not s.selected and s.lateral == LateralDisplay.OFF for s in states[1:]))
                    self.assertEqual(states[-1].speed, SpeedDisplay.SCC_REPORTED)
                else:
                    self.assertEqual(states[-1].lateral, LateralDisplay.SUSPENDED)

    def test_cancel_precedes_all_inputs_in_either_speed_preference(self):
        keys = [f.name for f in fields(Sample) if f.name != "cancel"]
        for bits in product((False, True), repeat=len(keys)):
            sample = Sample(cancel=True, **dict(zip(keys, bits)))
            for preference in SpeedPreference:
                state = observe(Preview(selected=True, preference=preference), sample)
                self.assertFalse(state.selected)
                self.assertTrue(state.cancelled and state.requires_rearm)
                self.assertIn(state.lateral, (LateralDisplay.OFF, LateralDisplay.UNAVAILABLE))
                self.assertNotEqual(state.speed, SpeedDisplay.STOCK_ACC)
                self.assertEqual(state.preference, preference)
                self.assertEqual(observe(state, Sample(main=True)).lateral, LateralDisplay.OFF)

    def test_steering_input_does_not_change_speed_or_request(self):
        for engaged in (False, True):
            base = Sample(main=True, stock_acc_reported_engaged=engaged)
            before, during, after = trace(base, replace(base, steering_input=True), base)
            self.assertEqual(during, before)
            self.assertEqual(after, before)
            self.assertEqual(after.lateral, LateralDisplay.REQUESTED)

    def test_accelerator_option_and_release(self):
        for disengage in (False, True):
            base = Sample(main=True, stock_acc_reported_engaged=True, disengage_on_accelerator=disengage)
            _, during, after = trace(base, replace(base, accelerator=True), base)
            self.assertEqual(during.speed, SpeedDisplay.OVERRIDE)
            self.assertEqual(after.speed, SpeedDisplay.STOCK_ACC)
            self.assertEqual(during.requires_rearm, disengage)
            self.assertEqual(after.requires_rearm, disengage)

    def test_temporary_inputs_never_clear_a_prior_suspension(self):
        for event in ({"brake": True}, {"cancel": True}, {"steering_disengage": True},
                      {"valid": False}, {"fault": True}, {"driver_ready": False}):
            states = trace(Sample(main=True, **event), Sample(main=True, steering_input=True),
                           Sample(main=True, accelerator=True), Sample(main=True))
            expected = LateralDisplay.OFF if event.get("cancel") else LateralDisplay.SUSPENDED
            self.assertTrue(all(s.lateral == expected for s in states[1:]))

    def test_invalid_main_off_sample_does_not_clear_previous_interruption(self):
        states = trace(
            Sample(main=True, brake=True),
            Sample(main=False, valid=False),
            Sample(main=True),
        )
        self.assertEqual(states[1].lateral, LateralDisplay.UNAVAILABLE)
        self.assertFalse(states[1].selected)
        self.assertEqual(states[2].lateral, LateralDisplay.SUSPENDED)

    def test_fault_and_driver_readiness_take_precedence_over_speed_engagement(self):
        for failure in ({"fault": True}, {"valid": False}, {"driver_ready": False}):
            for preference in SpeedPreference:
                with self.subTest(failure=failure, preference=preference):
                    states = trace(
                        Sample(main=True, stock_acc_reported_engaged=True),
                        Sample(main=True, stock_acc_reported_engaged=True,
                               brake=True, **failure),
                        Sample(main=True, stock_acc_reported_engaged=True),
                        preference=preference,
                    )
                    self.assertEqual(states[1].lateral, LateralDisplay.UNAVAILABLE)
                    self.assertEqual(states[1].speed, SpeedDisplay.UNKNOWN)
                    self.assertEqual(states[2].lateral, LateralDisplay.SUSPENDED)
                    self.assertEqual(states[2].preference, preference)

    def test_stale_stock_acc_signal_does_not_override_main_off(self):
        state = observe(Preview(), Sample(main=False, stock_acc_reported_engaged=True))
        self.assertEqual(state.lateral, LateralDisplay.OFF)
        self.assertEqual(state.speed, SpeedDisplay.UNKNOWN)

    def test_palisade_two_sample_lag_on_main_off(self):
        engaged = Sample(main=True, stock_acc_reported_engaged=True)
        lag = replace(engaged, main=False)
        for preference in SpeedPreference:
            states = trace(engaged, lag, lag, Sample(), Sample(main=True), preference=preference)
            self.assertEqual([s.speed for s in states], [
                SpeedDisplay.STOCK_ACC, SpeedDisplay.UNKNOWN, SpeedDisplay.UNKNOWN,
                SpeedDisplay.MANUAL, SpeedDisplay.MANUAL,
            ])
            self.assertEqual([s.lateral for s in states], [
                LateralDisplay.REQUESTED, LateralDisplay.OFF, LateralDisplay.OFF,
                LateralDisplay.OFF, LateralDisplay.REQUESTED,
            ])
            self.assertEqual([s.selected for s in states], [True, False, False, False, True])

    def test_conflict_cannot_substitute_for_clean_off(self):
        lag = Sample(stock_acc_reported_engaged=True)
        for prior in (Sample(main=True), Sample(main=True, brake=True)):
            states = trace(prior, lag, Sample(main=True))
            self.assertTrue(states[1].requires_rearm)
            self.assertEqual(states[-1].lateral, LateralDisplay.SUSPENDED)

    def test_main_off_during_override_does_not_clear_suspension(self):
        for name in ("brake", "accelerator", "cancel", "steering_disengage", "steering_input"):
            off = Sample(**{name: True})
            states = trace(Sample(main=True, brake=True), off, Sample(main=True), Sample(), Sample(main=True))
            self.assertEqual(states[1].lateral, LateralDisplay.OFF)
            self.assertEqual(states[2].lateral, LateralDisplay.OFF if name == "cancel" else LateralDisplay.SUSPENDED)
            self.assertEqual(states[4].lateral, LateralDisplay.REQUESTED)

    def test_pedal_while_cruise_available_for_both_preferences(self):
        for preference, pedal, engaged in product(SpeedPreference, ("brake", "accelerator"), (False, True)):
            normal = Sample(main=True, stock_acc_reported_engaged=engaged)
            before, during, after = trace(normal, replace(normal, **{pedal: True}), normal,
                                          preference=preference)
            self.assertTrue(before.selected and during.selected and after.selected)
            self.assertEqual(during.speed, SpeedDisplay.OVERRIDE)
            self.assertEqual(after.speed, before.speed)
            self.assertEqual(after.lateral, LateralDisplay.SUSPENDED if pedal == "brake" else LateralDisplay.REQUESTED)
            self.assertEqual(after.preference, preference)

    def test_study_preference_never_changes_reported_drive_status(self):
        keys = [f.name for f in fields(Sample)]
        for bits in product((False, True), repeat=len(keys)):
            sample = Sample(**dict(zip(keys, bits)))
            for suspended in (False, True):
                stock = observe(Preview(requires_rearm=suspended), sample)
                study = observe(
                    Preview(requires_rearm=suspended, preference=SpeedPreference.OPENPILOT),
                    sample,
                )
                self.assertEqual(replace(study, preference=SpeedPreference.STOCK), stock)

    def test_study_preference_changes_only_under_documented_conditions(self):
        original = Preview()
        keys = ("parked", "valid", "main", "stock_acc_reported_engaged",
                "fault", "driver_ready")
        for bits in product((False, True), repeat=len(keys)):
            sample = Sample(**dict(zip(keys, bits)))
            permitted = (sample.parked and sample.valid and not sample.main
                         and not sample.stock_acc_reported_engaged
                         and not sample.fault and sample.driver_ready)
            if permitted:
                changed = choose_preference(original, sample, SpeedPreference.OPENPILOT)
                self.assertEqual(replace(changed, preference=SpeedPreference.STOCK), original)
            else:
                with self.assertRaises(ValueError):
                    choose_preference(original, sample, SpeedPreference.OPENPILOT)

    def test_no_automatic_display_rearm_across_all_interruption_sequences(self):
        events = ("brake", "cancel", "steering_disengage", "fault", "steering_input", "accelerator", "disengage_on_accelerator")
        for bits in product((False, True), repeat=len(events)):
            if not (any(bits[:4]) or (bits[5] and bits[6])):
                continue
            interrupted = Sample(main=True, **dict(zip(events, bits)))
            states = trace(Sample(main=True), interrupted,
                           Sample(main=True), Sample(main=True), Sample(main=True))
            expected = LateralDisplay.OFF if interrupted.cancel else LateralDisplay.SUSPENDED
            self.assertIn(states[1].lateral, (expected, LateralDisplay.UNAVAILABLE))
            self.assertTrue(all(s.lateral == expected for s in states[2:]))

    def test_valid_off_then_on_resets_mock_request_only(self):
        states = trace(Sample(main=True, brake=True), Sample(), Sample(main=True))
        self.assertEqual([s.lateral for s in states], [
            LateralDisplay.SUSPENDED, LateralDisplay.OFF, LateralDisplay.REQUESTED,
        ])
        self.assertEqual(states[-1].speed, SpeedDisplay.MANUAL)


class IsolationAndBaselineTests(unittest.TestCase):
    def test_preview_has_no_vehicle_interface_imports(self):
        source = (ROOT / RESEARCH_PREFIX / "intent_preview.py").read_text()
        syntax = ast.parse(source)
        modules = set()
        for node in ast.walk(syntax):
            if isinstance(node, ast.Import):
                modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                modules.add(node.module)
        self.assertLessEqual(modules, {"dataclasses", "enum", "itertools", "unittest"})

    def test_preview_output_schema_is_display_only(self):
        self.assertEqual({f.name for f in fields(Preview)}, {
            "selected", "cancelled", "requires_rearm", "lateral", "speed", "preference",
        })

    def test_official_release_commit_is_in_current_branch_history(self):
        self.assertEqual(git("rev-parse", BASE + "^{commit}").strip(), BASE)
        subprocess.run(
            ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", BASE, "HEAD"],
            check=True,
        )

    def test_upstream_tree_unchanged_except_added_research_files(self):
        for entry in git("diff", "--name-status", "--no-renames", BASE, "--").splitlines():
            kind, path = entry.split("\t", 1)
            with self.subTest(path=path):
                self.assertEqual(kind, "A")
                self.assertTrue(path.startswith(RESEARCH_PREFIX) or path == ".github/workflows/palisade-preview.yml")

    def test_no_untracked_files_outside_research(self):
        paths = git("ls-files", "--others", "--exclude-standard").splitlines()
        self.assertTrue(all(path.startswith(RESEARCH_PREFIX) for path in paths))


if __name__ == "__main__":
    unittest.main(verbosity=2)
