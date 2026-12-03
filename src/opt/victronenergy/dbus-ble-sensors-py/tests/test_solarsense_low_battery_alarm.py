"""The SolarSense low-battery alarm: 3.2 V level, 0.4 V hysteresis.

Upstream ``dbus-ble-sensors`` (src/solarsense.c ``solarsense_alarms``, last
present at 65bc806 before it moved into victron-solarsense.c without the
alarm; src/ble-dbus.c ``alarm_level``/``update_alarm``) raises
/Alarms/LowBattery when /BatteryVoltage is below 3.2 V and, while the alarm
is active, adds the 0.4 V hysteresis to the level, so it clears only once
the voltage is back above 3.6 V.  If the voltage item is not valid the alarm
is left as it is.

The Python port tested the alarm with ``is True``.  The alarm is published as
the int 0/1 (``int(...)`` here, and ``DbusRoleService.add_alarm`` writes 0),
so ``is True`` never held: the alarm followed the voltage across 3.2 V on
every advert and the 3.6 V restore level never applied.  An absent voltage
raised ``TypeError``.  Same defect as the Ruuvi alarm fixed in PR #37.
"""
import os
import sys

sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..', 'ext'))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..', 'ext', 'velib_python'))

import pytest  # noqa: E402

from ble_device_victronenergy import BleDeviceVictronEnergy  # noqa: E402
from ble_role import BleRole  # noqa: E402

BleRole.load_classes(os.path.dirname(os.path.abspath(__file__)))

# The gui-v2 mock advertisement used by test_ble_device_victronenergy.
ADV = b'\x10\x00\x00\x00\xFF\x00\x00\x01\x05\x14\x00\x00\x74\x00\x00\x00\x00\x00\x00\xC0\xC2\x48\x77\x01'

ALARM = '/Alarms/LowBattery'


class FakeRoleService:
    """Resolves paths like DbusRoleService: ``'x'`` and ``'/x'`` are one path,
    a missing path reads as None."""

    def __init__(self):
        self.values = {}
        self[ALARM] = 0                     # DbusRoleService.add_alarm

    @staticmethod
    def _clear_path(path):
        return f"/{path.lstrip('/').rstrip('/')}"

    def __getitem__(self, path):
        return self.values.get(self._clear_path(path))

    def __setitem__(self, path, value):
        self.values[self._clear_path(path)] = value


_sensors = []


@pytest.fixture(autouse=True)
def _drop_fake_services():
    """BleDevice.__del__ disconnects its role services; these are fakes."""
    yield
    for device in _sensors:
        device._role_services.clear()
    _sensors.clear()


def make_sensor():
    device = BleDeviceVictronEnergy('012345678901')
    _sensors.append(device)
    device.configure(ADV)
    device._load_configuration()
    svc = FakeRoleService()
    device._role_services = {'meteo': svc}
    return device, svc


def evaluate(device, service, voltage):
    """Publish a voltage, then run the alarm the way
    BleDevice.handle_manufacturer_data does (DbusRoleService.update_alarm)."""
    service['BatteryVoltage'] = voltage
    for alarm in device.info['alarms']:
        service[alarm['name']] = alarm['update'](service)
    return service[ALARM]


def test_alarm_is_published_as_an_int():
    """The premise: the stored state is an int, which ``is True`` never is."""
    device, svc = make_sensor()
    assert evaluate(device, svc, 3.0) == 1
    assert type(svc[ALARM]) is int


def test_sets_below_level():
    device, svc = make_sensor()
    assert evaluate(device, svc, 3.19) == 1


def test_healthy_sensor_stays_clear():
    device, svc = make_sensor()
    for v in (3.21, 3.4, 3.59, 3.8):
        assert evaluate(device, svc, v) == 0


@pytest.mark.parametrize('voltage', [3.2, 3.3, 3.4, 3.5, 3.59])
def test_alarm_holds_inside_the_hysteresis_band(voltage):
    """Once set, the level is 3.6 V: recovering to 3.2..3.6 V keeps it."""
    device, svc = make_sensor()
    assert evaluate(device, svc, 3.1) == 1
    assert evaluate(device, svc, voltage) == 1


def test_alarm_clears_above_the_band():
    device, svc = make_sensor()
    assert evaluate(device, svc, 3.1) == 1
    assert evaluate(device, svc, 3.61) == 0
    # and once clear, the level is back to 3.2 V
    assert evaluate(device, svc, 3.4) == 0


def test_noise_at_the_level_changes_state_once():
    """A battery sitting at 3.2 V with +/-0.05 V of noise: one change, not
    one per crossing."""
    device, svc = make_sensor()
    states = [evaluate(device, svc, 3.2 + (0.05 if i % 2 else -0.05))
              for i in range(50)]
    changes = sum(1 for a, b in zip(states, states[1:]) if a != b)
    assert states[0] == 1
    assert changes == 0


@pytest.mark.parametrize('active', [0, 1])
def test_absent_voltage_keeps_the_state(active):
    """Upstream update_alarm returns early when the item is invalid."""
    device, svc = make_sensor()
    svc[ALARM] = active
    assert evaluate(device, svc, None) == active
