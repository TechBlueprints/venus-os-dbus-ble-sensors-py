"""A register's ``inval`` marker is tested on the raw field, as upstream does.

Upstream ``dbus-ble-sensors`` (src/ble-dbus.c ``load_int``) extracts the
field (shift, then mask to ``bits``) and compares *that* with ``inval``
before sign extension, ``xlate``, scale or bias.  The Python port compared
``inval`` with the value after all of them, so the marker was dead on every
register that is signed, scaled, biased or translated: a RuuviTag that
reports "not available" for its humidity published 163.84 %, a missing
temperature published -163.84 °C, and so on.

These tests write the marker into each register's own bits of a real
advertisement and check the parser drops that register.  Registers whose
marker cannot occur (wider than the field) are skipped.

The Ruuvi battery marker is 0x7ff, the Ruuvi spec's "2047: invalid / not
available" (ruuvi/docs, data-format-5-rawv2.md).  Upstream has 0x3ff, which
is a real reading: 1.6 V + 1023 mV = 2.623 V, inside the range a worn CR2477
spends weeks in.  Upstream drops those readings; the port must not.
"""
import os
import sys

sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..', 'ext'))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..', 'ext', 'velib_python'))

import pytest  # noqa: E402

from ble_device_ruuvi import BleDeviceRuuvi  # noqa: E402
from ble_device_victronenergy import BleDeviceVictronEnergy  # noqa: E402
from ble_role import BleRole  # noqa: E402

BleRole.load_classes(os.path.dirname(os.path.abspath(__file__)))

# Valid advertisements, one per model that declares invalid markers.
RUUVI_5 = (b'\x05\x11\x94\x55\xA8\xC8\x7D\x00\x64\xFF\x9C\x00\x00\x05\x78'
           b'\x10\x12\x34\x56\x78\x9A\xBC\xDE\xF0')
RUUVI_6 = (b'\x06\x0F\xA0\x55\xA8\xC8\x7D\x00\x7B\x01\x9F\x40\x20\x50\x00'
           b'\x01\x12\xAA\xBB\xCC')
SOLARSENSE = (b'\x10\x00\x00\x00\xFF\x00\x00\x01\x05\x14\x00\x00\x74\x00\x00'
              b'\x00\x00\x00\x00\xC0\xC2\x48\x77\x01')

MODELS = {
    'ruuvi5': (BleDeviceRuuvi, '012345332211', RUUVI_5),
    'ruuvi6': (BleDeviceRuuvi, '012345332212', RUUVI_6),
    'solarsense': (BleDeviceVictronEnergy, '012345678901', SOLARSENSE),
}


def configured(model):
    cls, mac, adv = MODELS[model]
    device = cls(mac)
    device.configure(adv)
    device._load_configuration()
    return device, adv


def reg_bits(reg):
    return reg.get('bits') or reg['type'].int_size() * 8


def with_raw(adv: bytes, reg: dict, raw: int) -> bytes:
    """``adv`` with ``raw`` written into ``reg``'s bits and nothing else."""
    bits = reg_bits(reg)
    shift = reg.get('shift') or 0
    offset = reg['offset']
    size = (bits + shift + 7) >> 3
    order = 'big' if 'REG_FLAG_BIG_ENDIAN' in reg.get('flags', []) else 'little'
    word = int.from_bytes(adv[offset:offset + size], order)
    mask = ((1 << bits) - 1) << shift
    word = (word & ~mask) | ((raw << shift) & mask)
    return adv[:offset] + word.to_bytes(size, order) + adv[offset + size:]


def parsed_names(device, adv):
    values = device._parse_manufacturer_data(adv)
    return {name for role_values in values.values() for name in role_values}


def marked_regs():
    """(model, reg name) for every published register with an invalid
    marker that fits in its field."""
    cases = []
    for model in MODELS:
        device, _ = configured(model)
        for reg in device.info['regs']:
            if 'REG_FLAG_INVALID' not in reg.get('flags', []):
                continue
            if reg.get('roles') and None in reg['roles']:
                continue                    # never published
            if reg['inval'] >= 1 << reg_bits(reg):
                continue                    # marker cannot occur
            cases.append((model, reg['name']))
    return cases


MARKED = marked_regs()


def reg_named(device, name):
    return next(r for r in device.info['regs'] if r['name'] == name)


def test_the_case_list_covers_both_drivers():
    """Guard the generator: if a driver's regs move, this must not go
    silently empty."""
    names = set(MARKED)
    assert ('ruuvi5', 'Temperature') in names
    assert ('ruuvi5', 'BatteryVoltage') in names
    assert ('ruuvi6', 'Luminosity') in names
    assert ('solarsense', 'CellTemperature') in names
    assert len(MARKED) >= 20


@pytest.mark.parametrize('model, name', MARKED)
def test_the_valid_advert_parses_the_register(model, name):
    device, adv = configured(model)
    assert name in parsed_names(device, adv)


@pytest.mark.parametrize('model, name', MARKED)
def test_the_marker_drops_the_register(model, name):
    device, adv = configured(model)
    reg = reg_named(device, name)
    assert name not in parsed_names(device, with_raw(adv, reg, reg['inval']))


@pytest.mark.parametrize('model, name', MARKED)
def test_the_value_next_to_the_marker_is_kept(model, name):
    """The test is on the marker alone, not a range around it."""
    device, adv = configured(model)
    reg = reg_named(device, name)
    assert name in parsed_names(device, with_raw(adv, reg, reg['inval'] - 1))


@pytest.mark.parametrize('model, name, raw, unfixed', [
    ('ruuvi5', 'Temperature', 0x8000, -163.84),
    ('ruuvi5', 'Humidity', 0xffff, 163.8375),
    ('ruuvi5', 'Pressure', 0xffff, 1155.35),
    ('ruuvi5', 'AccelX', 0x8000, -32.768),
    ('ruuvi5', 'TxPower', 0x1f, 22.0),
    ('ruuvi5', 'BatteryVoltage', 0x7ff, 3.647),
    ('ruuvi6', 'PM25', 0xffff, 6553.5),
    ('solarsense', 'CellTemperature', 0x7ff, 144.7),
    ('solarsense', 'BatteryVoltage', 0xff, 4.25),
])
def test_marker_no_longer_publishes_a_number(model, name, raw, unfixed):
    """The values the unfixed parser published for "not available"."""
    device, adv = configured(model)
    reg = reg_named(device, name)
    values = device._parse_manufacturer_data(with_raw(adv, reg, raw))
    published = [v[name] for v in values.values() if name in v]
    assert published == [], f"{name} published {published}, was {unfixed}"


def test_ruuvi_battery_2v623_is_a_reading():
    """Raw 1023 is upstream's marker but a real 2.623 V by the Ruuvi spec."""
    device, adv = configured('ruuvi5')
    reg = reg_named(device, 'BatteryVoltage')
    values = device._parse_manufacturer_data(with_raw(adv, reg, 0x3ff))
    assert values['temperature']['BatteryVoltage'] == pytest.approx(2.623)
    assert values['movement']['BatteryVoltage'] == pytest.approx(2.623)


def test_ruuvi_battery_top_of_range_is_a_reading():
    """2046 is the spec's highest valid value: 3.646 V."""
    device, adv = configured('ruuvi5')
    reg = reg_named(device, 'BatteryVoltage')
    values = device._parse_manufacturer_data(with_raw(adv, reg, 2046))
    assert values['temperature']['BatteryVoltage'] == pytest.approx(3.646)
