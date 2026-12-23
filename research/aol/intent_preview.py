"""Offline, display-only cruise intent preview.

No vehicle interfaces, device services, CAN messages, steering commands,
throttle commands, brake commands or control authorization. Synthetic inputs
are deliberately not mapped to any real vehicle messages.

Run the included tests with:
    python3 research/aol/intent_preview.py
"""
from dataclasses import dataclass, replace
from enum import Enum
from itertools import product
import unittest


class SpeedPreference(str, Enum):
    STOCK = "Stock ACC study"
    OPENPILOT = "openpilot longitudinal study (offline only)"


class LateralDisplay(str, Enum):
    OFF = "Off"
    REQUESTED = "Requested (preview only)"
    SUSPENDED = "Suspended; explicit rearm needed"
    UNAVAILABLE = "Unavailable"


class SpeedDisplay(str, Enum):
    MANUAL = "Manual speed (preview)"
    STOCK_ACC = "Stock ACC reported engaged (preview)"
    OVERRIDE = "Driver override (preview)"
    SCC_REPORTED = "SCC still reported after CANCEL"
    UNKNOWN = "Speed status unavailable"


@dataclass(frozen=True)
class Sample:
    """Fictional dashboard inputs, not a Hyundai or openpilot interface."""
    main: bool = False
    stock_acc_reported_engaged: bool = False
    brake: bool = False
    accelerator: bool = False
    cancel: bool = False
    steering_input: bool = False
    steering_disengage: bool = False
    disengage_on_accelerator: bool = False
    fault: bool = False
    driver_ready: bool = True
    valid: bool = True
    parked: bool = False


@dataclass(frozen=True)
class Preview:
    selected: bool = False
    cancelled: bool = False
    requires_rearm: bool = False
    lateral: LateralDisplay = LateralDisplay.OFF
    speed: SpeedDisplay = SpeedDisplay.MANUAL
    preference: SpeedPreference = SpeedPreference.STOCK


def observe(previous: Preview, sample: Sample) -> Preview:
    """Describe driver intent only; never decide whether steering is permitted."""
    unavailable = not sample.valid or sample.fault or not sample.driver_ready
    interrupted = (sample.brake or sample.cancel or sample.steering_disengage
                   or (sample.accelerator and sample.disengage_on_accelerator))
    # An ordinary wheel input changes the input label only. A prior suspension
    # still needs a clean MAIN-off sample, with no wheel or pedal input.
    clean_off = not (sample.main or sample.steering_input or sample.accelerator or interrupted)
    # The selection and current request status are independent. A valid MAIN
    # off observation clears the selection; an interruption never auto-recovers.
    conflict = not sample.main and sample.stock_acc_reported_engaged
    rearm = previous.requires_rearm or interrupted or unavailable or conflict
    if clean_off and not unavailable and not conflict:
        rearm = False

    cancelled = sample.cancel or (previous.cancelled and rearm)

    if unavailable:
        lateral = LateralDisplay.UNAVAILABLE
    elif cancelled or not sample.main:
        lateral = LateralDisplay.OFF
    elif rearm:
        lateral = LateralDisplay.SUSPENDED
    else:
        lateral = LateralDisplay.REQUESTED

    # Report the fictional stock system's engagement, rather than initiating it
    # on SET/RESUME. Unknown and override states take precedence.
    if unavailable or conflict:
        speed = SpeedDisplay.UNKNOWN
    elif cancelled:
        speed = SpeedDisplay.SCC_REPORTED if sample.stock_acc_reported_engaged else SpeedDisplay.MANUAL
    elif interrupted or sample.accelerator:
        speed = SpeedDisplay.OVERRIDE
    elif sample.main and sample.stock_acc_reported_engaged:
        speed = SpeedDisplay.STOCK_ACC
    else:
        speed = SpeedDisplay.MANUAL

    return Preview(
        selected=sample.main and sample.valid and not cancelled,
        cancelled=cancelled,
        requires_rearm=rearm,
        lateral=lateral,
        speed=speed,
        preference=previous.preference,
    )


def choose_preference(previous: Preview, sample: Sample,
                      preference: SpeedPreference) -> Preview:
    """Change an offline study preference only; not a vehicle setting."""
    if not isinstance(preference, SpeedPreference):
        raise ValueError("Invalid offline study preference")
    if not (sample.parked and sample.valid and not sample.main
            and not sample.stock_acc_reported_engaged
            and not sample.fault and sample.driver_ready):
        raise ValueError("Parked, disengaged and valid preview required")
    return replace(previous, preference=preference)


class PreviewTests(unittest.TestCase):
    def test_main_on_manual_speed(self):
        result = observe(Preview(), Sample(main=True))
        self.assertTrue(result.selected)
        self.assertEqual(result.lateral, LateralDisplay.REQUESTED)
        self.assertEqual(result.speed, SpeedDisplay.MANUAL)

    def test_stock_acc_independent_of_lateral_request(self):
        result = observe(Preview(), Sample(main=True, stock_acc_reported_engaged=True))
        self.assertEqual(result.speed, SpeedDisplay.STOCK_ACC)
        result = observe(result, Sample(main=True))
        self.assertEqual(result.speed, SpeedDisplay.MANUAL)
        self.assertEqual(result.lateral, LateralDisplay.REQUESTED)

    def test_disengagement_suspends_and_release_does_not_rearm(self):
        for name in ("brake", "steering_disengage"):
            with self.subTest(name=name):
                requested = observe(Preview(), Sample(main=True))
                result = observe(requested, Sample(main=True, **{name: True}))
                self.assertTrue(result.selected)
                self.assertEqual(result.lateral, LateralDisplay.SUSPENDED)
                self.assertEqual(result.speed, SpeedDisplay.OVERRIDE)
                self.assertEqual(observe(result, Sample(main=True)).lateral,
                                 LateralDisplay.SUSPENDED)
                off = observe(result, Sample())
                self.assertEqual(off.lateral, LateralDisplay.OFF)
                self.assertEqual(observe(off, Sample(main=True)).lateral,
                                 LateralDisplay.REQUESTED)

    def test_cancel_is_full_off_until_clean_reselection(self):
        state = observe(Preview(), Sample(main=True, stock_acc_reported_engaged=True))
        for sample in (Sample(main=True, cancel=True), Sample(main=True), Sample(valid=False),
                       Sample(main=True, accelerator=True), Sample(main=True)):
            state = observe(state, sample)
            self.assertFalse(state.selected)
            self.assertTrue(state.cancelled)
            if sample.valid:
                self.assertEqual(state.lateral, LateralDisplay.OFF)
                self.assertEqual(state.speed, SpeedDisplay.MANUAL)
        state = observe(state, Sample())
        self.assertFalse(state.cancelled)
        self.assertEqual(observe(state, Sample(main=True)).lateral, LateralDisplay.REQUESTED)

    def test_fault_or_invalid_sample_blocks_and_requires_rearm(self):
        for overrides in ({"fault": True}, {"driver_ready": False}, {"valid": False}):
            with self.subTest(overrides=overrides):
                result = observe(Preview(), Sample(main=True, **overrides))
                self.assertEqual(result.lateral, LateralDisplay.UNAVAILABLE)
                self.assertEqual(result.speed, SpeedDisplay.UNKNOWN)
                self.assertEqual(observe(result, Sample(main=True)).lateral,
                                 LateralDisplay.SUSPENDED)

    def test_main_off_never_reports_request_or_stock_acc(self):
        result = observe(Preview(), Sample(stock_acc_reported_engaged=True))
        self.assertFalse(result.selected)
        self.assertEqual(result.lateral, LateralDisplay.OFF)
        self.assertEqual(result.speed, SpeedDisplay.UNKNOWN)

    def test_study_preference_is_parked_only_and_has_no_control_effect(self):
        for sample in (Sample(), Sample(parked=True, main=True),
                       Sample(parked=True, valid=False), Sample(parked=True, fault=True),
                       Sample(parked=True, stock_acc_reported_engaged=True)):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                choose_preference(Preview(), sample, SpeedPreference.OPENPILOT)

        choice = choose_preference(Preview(), Sample(parked=True), SpeedPreference.OPENPILOT)
        self.assertEqual(choice.preference, SpeedPreference.OPENPILOT)
        self.assertEqual(observe(choice, Sample(main=True)).speed, SpeedDisplay.MANUAL)
        self.assertEqual(observe(choice, Sample(main=True)).lateral, LateralDisplay.REQUESTED)
        self.assertEqual(choose_preference(choice, Sample(parked=True),
                                          SpeedPreference.STOCK).preference, SpeedPreference.STOCK)

    def test_exhaustive_current_sample_suppresses_request_on_interruption(self):
        keys = ("main", "stock_acc_reported_engaged", "brake", "accelerator",
                "cancel", "steering_disengage", "fault", "driver_ready", "valid",
                "steering_input", "disengage_on_accelerator")
        for bits in product((False, True), repeat=len(keys)):
            sample = Sample(**dict(zip(keys, bits)))
            for prior in (Preview(), Preview(requires_rearm=True)):
                result = observe(prior, sample)
                if (not sample.main or sample.brake
                    or (sample.accelerator and sample.disengage_on_accelerator)
                    or sample.cancel or sample.steering_disengage or sample.fault
                    or not sample.driver_ready or not sample.valid
                    or prior.requires_rearm):
                    self.assertNotEqual(result.lateral, LateralDisplay.REQUESTED)


if __name__ == "__main__":
    unittest.main(verbosity=2)
