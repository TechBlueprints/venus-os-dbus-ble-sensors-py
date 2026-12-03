"""A register on its invalid marker keeps its last value for two hours.

Since #42 a marker (RAWv2 0x8000 temperature, 0x7ff battery, ...) drops the
register from the advert, so its D-Bus path keeps the last reading.  Clint,
2026-12-03: "It should keep the last value for a reasonable timeout, say 2
hours?"  So a run of markers holds the reading for
``BleDevice.MARKER_HOLD_SECONDS`` and then publishes the path as invalid;
any valid reading ends the run.

These drive real Ruuvi adverts through the real ``DbusRoleService``,
``vedbus`` and ``SensorPublisher`` (the harness from
``test_role_service_batching``), with the monotonic clock under the test's
control.
"""
import logging
import os
import sys

sys.path.insert(1, os.path.dirname(__file__))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..', 'ext'))

import pytest  # noqa: E402

from ble_device import BleDevice  # noqa: E402
from test_role_service_batching import (  # noqa: E402,F401
    harness, ruuvi_frame, ruuvi_with_service)

HOLD = 2 * 3600


def send(dev, clock, frame, advance=1.0):
    clock[0] += advance
    dev.handle_manufacturer_data(bytes(frame))


def reading(temperature=14.4, humidity=30.3, pressure=873.5, battery=2.67, seq=0):
    return bytearray(ruuvi_frame(temperature, humidity, pressure, battery, seq=seq))


def temperature_marker(humidity=30.3, seq=0):
    """RAWv2: 0x8000 is 'temperature not available'."""
    frame = reading(humidity=humidity, seq=seq)
    frame[1:3] = (0x8000).to_bytes(2, 'big')
    return frame


def battery_marker(seq=0):
    """RAWv2: the 11-bit battery field at 2047 (0x7ff) is 'not available'."""
    frame = reading(seq=seq)
    power = int.from_bytes(frame[13:15], 'big')
    frame[13:15] = ((0x7ff << 5) | (power & 0x1f)).to_bytes(2, 'big')
    return frame


def test_the_hold_is_two_hours():
    assert BleDevice.MARKER_HOLD_SECONDS == HOLD


def test_a_marker_keeps_the_last_value_inside_the_hold(harness):
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(14.4))
    send(dev, harness, temperature_marker())
    send(dev, harness, temperature_marker(seq=1), advance=HOLD - 2)
    assert svc['Temperature'] == pytest.approx(14.4)


def test_a_marker_run_past_the_hold_publishes_invalid(harness):
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(14.4))
    send(dev, harness, temperature_marker())
    send(dev, harness, temperature_marker(humidity=31.0, seq=1), advance=HOLD)
    assert svc['Temperature'] is None
    # Only the marked register goes invalid; the rest of the advert lands.
    assert svc['Humidity'] == pytest.approx(31.0)


def test_a_valid_reading_restarts_the_hold(harness):
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(14.4))
    send(dev, harness, temperature_marker())
    send(dev, harness, reading(14.6, seq=1), advance=HOLD - 100)
    send(dev, harness, temperature_marker(seq=2))
    # 2 h after the first marker, but only just over 100 s into this run.
    send(dev, harness, temperature_marker(seq=3), advance=200)
    assert svc['Temperature'] == pytest.approx(14.6)
    send(dev, harness, temperature_marker(seq=4), advance=HOLD)
    assert svc['Temperature'] is None


def test_a_reading_after_expiry_restores_the_path(harness):
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(14.4))
    send(dev, harness, temperature_marker())
    send(dev, harness, temperature_marker(seq=1), advance=HOLD)
    assert svc['Temperature'] is None
    send(dev, harness, reading(14.8, seq=2))
    assert svc['Temperature'] == pytest.approx(14.8)


def test_an_expired_battery_goes_invalid_and_the_alarm_holds(harness):
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(battery=2.67))
    send(dev, harness, battery_marker())
    send(dev, harness, battery_marker(seq=1), advance=HOLD)
    assert svc['BatteryVoltage'] is None
    assert svc['/Alarms/LowBattery'] == 0


def test_an_offset_change_during_a_marker_run_uses_the_held_reading(harness):
    """Before this change a marker advert set the role's raw temperature to
    None, so changing the offset then raised TypeError (None + offset)."""
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(14.4))
    send(dev, harness, temperature_marker())
    svc.ble_role.offset_update(svc, 2)
    assert svc['Temperature'] == pytest.approx(16.4)


def test_an_offset_change_after_expiry_writes_no_stale_reading(harness):
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(14.4))
    send(dev, harness, temperature_marker())
    send(dev, harness, temperature_marker(seq=1), advance=HOLD)
    svc.ble_role.offset_update(svc, 2)
    assert svc['Temperature'] is None


def test_a_marker_is_not_a_warning_on_every_advert(harness, caplog):
    dev, svc = ruuvi_with_service()
    send(dev, harness, reading(14.4))
    with caplog.at_level(logging.DEBUG):
        for i in range(5):
            send(dev, harness, temperature_marker(seq=i + 1))
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []
