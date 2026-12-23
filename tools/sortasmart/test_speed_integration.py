"""Exercise settings callbacks and pinned Palisade configuration without vehicle I/O."""
import unittest

from opendbc.car import gen_empty_fingerprint
from opendbc.car.hyundai.interface import CarInterface
from opendbc.car.hyundai.values import CAR

import test_speed_setting as ui


class PalisadeIntegrationTest(unittest.TestCase):
  def setUp(self):
    self.screen = ui.SpeedSettingTest()
    self.screen.setUp()
    self.check_mode(False)

  def check_mode(self, use_openpilot):
    cp = CarInterface.get_params(CAR.HYUNDAI_PALISADE, gen_empty_fingerprint(), [],
                                 self.screen.params.get_bool(ui.KEY), is_release=False, docs=False)
    self.assertTrue(cp.alphaLongitudinalAvailable)
    self.assertEqual(cp.openpilotLongitudinalControl, use_openpilot)
    self.assertEqual(cp.pcmCruise, not use_openpilot)
    self.screen.ui.CP = cp
    self.screen.load()
    self.assertEqual(self.screen.item.initial_state, use_openpilot)

  def test_factory_confirm_and_restore(self):
    self.screen.request()[1](1)
    self.check_mode(True)
    self.screen.item.callback(False)
    self.check_mode(False)

  def test_cancel_keeps_factory(self):
    self.screen.request()[1](0)
    self.check_mode(False)

  def test_onroad_transition_during_dialog_keeps_factory(self):
    _, confirm = self.screen.request()
    self.screen.ui.is_offroad.return_value = False
    confirm(1)
    self.check_mode(False)


if __name__ == "__main__":
  unittest.main()
