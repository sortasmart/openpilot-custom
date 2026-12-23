"""Run in a separate offline process. No device services, driving commands or vehicle I/O."""

import ast
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from opendbc.car import gen_empty_fingerprint
from opendbc.car.hyundai.interface import CAR, CarInterface
from opendbc.car.hyundai.carstate import CarState
from opendbc.car.structs import car
from intent_preview import Preview, Sample, observe, LateralDisplay

# Only alert annotations and alert text depend on these services. No alert rendering.
messaging = ModuleType("openpilot.cereal.messaging")
messaging.SubMaster = object
calibration = ModuleType("openpilot.selfdrive.locationd.calibrationd")
calibration.MIN_SPEED_FILTER = None
with patch.dict(sys.modules, {messaging.__name__: messaging, calibration.__name__: calibration}):
  from openpilot.selfdrive.car.car_events import CarEvents, EventName
  from openpilot.selfdrive.selfdrived.events import Events, EVENT_NAME
  from openpilot.selfdrive.selfdrived.state import StateMachine

ROOT = Path(__file__).resolve().parents[2] / "openpilot/selfdrive"


def stock_statement(path, prefix):
  """Use the exact v1.0 statement and fail if it moves or becomes ambiguous."""
  source = (ROOT / path).read_text()
  matches = [
    node for node in ast.walk(ast.parse(source)) if isinstance(node, (ast.If, ast.Assign)) and source.splitlines()[node.lineno - 1].strip().startswith(prefix)
  ]
  if len(matches) != 1:
    raise ValueError(f"Expected one stock statement for {prefix}")
  return compile(ast.Module(body=matches, type_ignores=[]), path, "exec")


PEDAL = stock_statement("selfdrived/selfdrived.py", "if (CS.gasPressed")
CAN = stock_statement("selfdrived/selfdrived.py", "if CS.canTimeout:")
FLAGS = [stock_statement("controls/controlsd.py", key) for key in ("standstill = abs(CS.vEgo)", "CC.latActive =", "CC.longActive =")]


class Bench:
  def __init__(self, op=False, gas_exit=False):
    self.CP = CarInterface.get_params(CAR.HYUNDAI_PALISADE, gen_empty_fingerprint(), [], op, is_release=False, docs=False)
    if self.CP.openpilotLongitudinalControl != op or self.CP.pcmCruise == op:
      raise ValueError("Unexpected Palisade configuration")
    self.buttons = CarState(self.CP)
    self.car_events = CarEvents(self.CP)
    self.machine = StateMachine()
    self.CS_prev = car.CarState.new_message()
    self.disengage_on_accelerator = gas_exit
    self.preview = Preview()

  def step(self, *, main=True, available=None, scc=False, button=None, pressed=False, **changes):
    cs = car.CarState.new_message(gearShifter="drive", canValid=True, vEgo=20.0)
    cs.cruiseState.available = main if available is None else available
    cs.cruiseState.enabled = scc
    if button:
      cs.buttonEvents = [dict(type=button, pressed=pressed)]
    cs.buttonEnable = self.buttons.update_button_enable(cs.buttonEvents)
    for field, value in changes.items():
      setattr(cs, field, value)
    self.events = Events()
    env = dict(CS=cs, self=self, EventName=EventName)
    if cs.canValid:
      self.events.add_from_msg(self.car_events.update(cs, self.CS_prev, car.CarControl.new_message()).to_msg())
      exec(PEDAL, env)
    exec(CAN, env)
    enabled, active = self.machine.update(self.events)
    self.sm = dict(selfdriveState=SimpleNamespace(active=active), onroadEvents=self.events.to_msg())
    flags = SimpleNamespace(enabled=enabled)
    env["CC"] = flags
    for statement in FLAGS:
      exec(statement, env)
    self.CS_prev = cs
    self.preview = observe(
      self.preview,
      Sample(
        main=main,
        stock_acc_reported_engaged=scc,
        brake=cs.brakePressed,
        accelerator=cs.gasPressed,
        steering_input=cs.steeringPressed,
        steering_disengage=cs.steeringDisengage,
        disengage_on_accelerator=self.disengage_on_accelerator,
        cancel=button == "cancel",
        valid=cs.canValid and not cs.canTimeout,
        fault=cs.steerFaultPermanent or cs.steerFaultTemporary,
      ),
    )
    self.names = {EVENT_NAME[n] for n in self.events.names}
    self.active = active
    return flags.latActive, flags.longActive

  def engage(self):
    self.step(main=False)
    self.step(button="mainCruise", pressed=True)
    return self.step(button="decelCruise", scc=self.CP.pcmCruise)


class Engagement(unittest.TestCase):
  def test_main_alone_only_selects_preview(self):
    for op in (False, True):
      b = Bench(op)
      b.step(main=False)
      for pressed in (True, False):
        self.assertEqual(b.step(button="mainCruise", pressed=pressed), (False, False))
        self.assertEqual(b.preview.lateral, LateralDisplay.REQUESTED)

  def test_factory_requires_permitted_scc_edge(self):
    b = Bench()
    b.step()
    self.assertEqual(b.step(scc=True, blockPcmEnable=True), (False, False))
    self.assertEqual(b.step(scc=True), (False, False))
    b.step()
    self.assertEqual(b.step(scc=True), (True, False))
    self.assertIn("pcmEnable", b.names)
    self.assertEqual(b.step(), (False, False))
    self.assertEqual(b.preview.lateral, LateralDisplay.REQUESTED)

  def test_op_speed_button_edges(self):
    for button in ("decelCruise", "accelCruise"):
      b = Bench(True)
      self.assertEqual(b.step(button=button, pressed=True), (False, False))
      self.assertEqual(b.step(button=button), (True, True))
      self.assertIn("buttonEnable", b.names)

  def test_main_button_is_not_an_availability_switch_in_op_fixture(self):
    b = Bench(True)
    b.engage()
    self.assertEqual(b.step(main=False, available=True, button="mainCruise", pressed=True), (True, True))
    self.assertEqual(b.preview.lateral, LateralDisplay.OFF)
    self.assertEqual(b.step(main=False, available=False), (False, False))

  def test_factory_main_off_even_with_lagging_scc(self):
    b = Bench()
    b.engage()
    self.assertEqual(b.step(main=False, scc=True), (False, False))
    self.assertIn("wrongCarMode", b.names)
    self.assertFalse(b.preview.selected)

  def test_wheel_and_gas_overlap(self):
    for op in (False, True):
      b = Bench(op)
      self.assertEqual(b.engage(), (True, op))
      self.assertEqual(b.step(scc=not op, steeringPressed=True), (True, op))
      self.assertIn("steerOverride", b.names)
      self.assertEqual(b.step(scc=not op, steeringPressed=True, gasPressed=True), (True, False))
      self.assertEqual(b.preview.lateral, LateralDisplay.REQUESTED)
      self.assertEqual(b.step(scc=not op), (True, op))

  def test_pedal_or_explicit_steering_exit(self):
    for op in (False, True):
      for field in ("brakePressed", "gasPressed", "steeringDisengage"):
        with self.subTest(op=op, field=field):
          b = Bench(op, gas_exit=True)
          b.engage()
          self.assertEqual(b.step(scc=not op, **{field: True}), (False, False))
          self.assertIn("steerDisengage" if field == "steeringDisengage" else "pedalPressed", b.names)
          self.assertEqual(b.step(scc=not op), (False, False))
          self.assertEqual(b.preview.lateral, LateralDisplay.SUSPENDED)

  def test_cancel_and_scc_drop_are_distinct(self):
    b = Bench()
    b.engage()
    self.assertEqual(b.step(button="cancel", pressed=True, scc=True), (True, False))
    self.assertNotIn("buttonCancel", b.names)
    self.assertTrue(b.preview.cancelled)
    self.assertFalse(b.preview.selected)
    self.assertEqual(b.preview.speed.name, "SCC_REPORTED")
    self.assertEqual(b.step(scc=False), (False, False))
    self.assertIn("pcmDisable", b.names)
    b = Bench(True)
    b.engage()
    self.assertEqual(b.step(button="cancel", pressed=True), (False, False))
    self.assertIn("buttonCancel", b.names)
    self.assertEqual(b.preview.lateral, LateralDisplay.OFF)
    self.assertEqual(b.step(), (False, False))
    self.assertFalse(b.preview.selected)

  def test_faults_and_corrupt_input(self):
    for op in (False, True):
      for changes in (dict(steerFaultPermanent=True), dict(canValid=False), dict(canTimeout=True, canValid=False)):
        b = Bench(op)
        b.engage()
        self.assertEqual(b.step(scc=not op, **changes), (False, False))
        self.assertEqual(b.preview.lateral, LateralDisplay.UNAVAILABLE)
        self.assertEqual(b.step(scc=not op), (False, False))

  def test_temporary_steering_fault_masks_lateral_flag(self):
    for op in (False, True):
      b = Bench(op)
      b.engage()
      self.assertEqual(b.step(scc=not op, steerFaultTemporary=True), (False, op))
      self.assertTrue(b.active)
      self.assertEqual(b.step(scc=not op), (True, op))
      self.assertEqual(b.preview.lateral, LateralDisplay.SUSPENDED)

  def test_conflicting_reports_then_clean_main_cycle(self):
    b = Bench()
    b.engage()
    for scc in (True, True, False):
      self.assertEqual(b.step(main=False, scc=scc), (False, False))
      self.assertEqual(b.preview.lateral, LateralDisplay.OFF)
    self.assertEqual(b.step(), (False, False))
    self.assertEqual(b.preview.lateral, LateralDisplay.REQUESTED)

  def test_brake_with_gas_and_wheel_input(self):
    for op in (False, True):
      b = Bench(op)
      b.engage()
      self.assertEqual(b.step(scc=not op, steeringPressed=True, gasPressed=True, brakePressed=True), (False, False))
      self.assertTrue({"steerOverride", "gasPressedOverride", "pedalPressed"} <= b.names)
      self.assertEqual(b.preview.lateral, LateralDisplay.SUSPENDED)

  def test_no_speed_authority_from_main_or_gas_release(self):
    for op in (False, True):
      b = Bench(op)
      for gas in (False, True, False):
        self.assertEqual(b.step(gasPressed=gas), (False, False))
        self.assertEqual(b.preview.lateral, LateralDisplay.REQUESTED)

  def test_simultaneous_enable_and_brake(self):
    for op in (False, True):
      b = Bench(op)
      b.step()
      self.assertEqual(b.step(button="decelCruise", scc=not op, brakePressed=True), (False, False))
      self.assertIn("pedalPressed", b.names)


if __name__ == "__main__":
  unittest.main()
