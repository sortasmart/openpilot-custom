"""Run with python3 -B tools/sortasmart/test_speed_setting.py from the v1.0 checkout."""
from pathlib import Path
import runpy
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[2] / "openpilot/selfdrive/ui/layouts/settings/developer.py"
KEY = "AlphaLongitudinalEnabled"
CYCLE = "OnroadCycleRequested"


class SpeedSettingTest(unittest.TestCase):
  def setUp(self):
    self.values = {}
    self.params = Mock()
    self.params.get_bool.side_effect = lambda k: self.values.get(k, False)
    self.params.put_bool.side_effect = lambda k, v, block: self.values.update({k: v})
    self.params.remove.side_effect = lambda k: self.values.pop(k, None)
    self.ui = Mock(engaged=False)
    self.ui.CP = SimpleNamespace(carFingerprint="HYUNDAI_PALISADE", alphaLongitudinalAvailable=True)
    self.ui.is_offroad.return_value = True
    self.gui = Mock()

    def toggle(title, description, **kwargs):
      item = Mock(**kwargs)
      item.title = title()
      item.description = description() if callable(description) else description
      return item

    widgets = SimpleNamespace(Widget=object, DialogResult=SimpleNamespace(CONFIRM=1))
    modules = {
      "openpilot.common.params": SimpleNamespace(Params=lambda: self.params),
      "openpilot.selfdrive.ui.widgets.ssh_key": SimpleNamespace(ssh_key_item=Mock()),
      "openpilot.selfdrive.ui.ui_state": SimpleNamespace(ui_state=self.ui),
      "openpilot.system.ui.widgets": widgets,
      "openpilot.system.ui.widgets.list_view": SimpleNamespace(toggle_item=toggle),
      "openpilot.system.ui.widgets.scroller_tici": SimpleNamespace(Scroller=Mock()),
      "openpilot.system.ui.widgets.confirm_dialog": SimpleNamespace(ConfirmDialog=lambda content, *a, **kw: (content, kw["callback"])),
      "openpilot.system.ui.lib.application": SimpleNamespace(gui_app=self.gui),
      "openpilot.system.ui.lib.multilang": SimpleNamespace(tr=str, tr_noop=str),
    }
    with patch.dict(sys.modules, modules):
      self.layout = runpy.run_path(str(SOURCE))["DeveloperLayout"]
    self.load()

  def load(self):
    self.panel = self.layout()
    self.panel._update_toggles()
    self.item = self.panel._alpha_long_toggle
    self.params.put_bool.reset_mock()

  def request(self):
    self.item.callback(True)
    self.params.put_bool.assert_not_called()
    return self.gui.push_widget.call_args.args[0]

  def test_default_and_warning(self):
    self.assertFalse(self.item.initial_state)
    content, _ = self.request()
    self.assertIn("Hyundai Smart Cruise Control (default)", content)
    self.assertIn("may disable Automatic Emergency Braking (AEB)", content)
    self.assertIn("Alpha", content)

  def test_cancel(self):
    self.request()[1](0)
    self.params.put_bool.assert_not_called()
    self.item.action_item.set_state.assert_called_with(False)

  def test_confirm_persist_and_return_to_factory(self):
    self.request()[1](1)
    self.assertTrue(self.values[KEY] and self.values.pop(CYCLE))
    self.load()
    self.assertTrue(self.item.initial_state)
    self.item.callback(False)
    self.assertFalse(self.values[KEY])
    self.assertTrue(self.values[CYCLE])

  def test_release_and_unsupported(self):
    for release, available in [(True, True), (False, False)]:
      self.values.update(IsReleaseBranch=release, AlphaLongitudinalEnabled=True)
      self.ui.CP.alphaLongitudinalAvailable = available
      self.load()
      self.item.set_visible.assert_called_with(False)
      self.assertNotIn(KEY, self.values)
      self.assertFalse(self.item.enabled())
      self.item.callback(True)
      self.gui.push_widget.assert_not_called()

  def test_missing_vehicle(self):
    self.ui.CP = None
    self.load()
    self.item.set_visible.assert_called_with(False)
    self.assertFalse(self.item.enabled())

  def test_onroad_blocks_both_directions(self):
    self.ui.is_offroad.return_value = False
    self.assertFalse(self.item.enabled())
    for state in [True, False]:
      self.item.callback(state)
    self.params.put_bool.assert_not_called()
    self.gui.push_widget.assert_not_called()

  def test_confirmation_rechecks_context(self):
    for change in ("onroad", "engaged", "missing", "different", "unsupported"):
      with self.subTest(change=change):
        self.setUp()
        _, confirm = self.request()
        if change == "onroad":
          self.ui.is_offroad.return_value = False
        elif change == "engaged":
          self.ui.engaged = True
        elif change == "missing":
          self.ui.CP = None
        elif change == "different":
          self.ui.CP.carFingerprint = "OTHER"
        else:
          self.ui.CP.alphaLongitudinalAvailable = False
        confirm(1)
        self.params.put_bool.assert_not_called()

  def test_other_vehicle_keeps_stock_label_and_engagement_gate(self):
    self.ui.CP.carFingerprint = "OTHER"
    self.ui.is_offroad.return_value = False
    self.load()
    self.assertEqual(self.item.title, "openpilot Longitudinal Control (Alpha)")
    self.assertNotIn("Hyundai", self.item.description)
    self.assertTrue(self.item.enabled())
    self.ui.engaged = True
    self.assertFalse(self.item.enabled())


if __name__ == "__main__":
  unittest.main()
