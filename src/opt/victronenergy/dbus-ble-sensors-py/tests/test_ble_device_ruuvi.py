import sys
import os
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..', 'ext'))
sys.path.insert(1, os.path.join(os.path.dirname(__file__), '..', 'ext', 'velib_python'))
from ble_device_base_tests import BleDeviceBaseTests
from ble_device_ruuvi import BleDeviceRuuvi

class BleDeviceRuuviTests(BleDeviceBaseTests):
    # To be executed with command : python3 -m unittest test_ble_device_ruuvi.py

    def setUp(self):
        super().setUp(BleDeviceRuuvi, '012345332211')

    def test_parsing_1(self):
        # 05 11 94 55 A8 C8 7D 00 64 FF 9C 00 00 05 78 10 12 34 56 78 9A BC DE F0
        #
        # 05    : Device type
        # 1194  : Temperature, (MSB)0001 0001 1001 0100(LSB) = 4500, Scale 200 => 4500/200 = 22.5
        # 55A8  : Humidity, (MSB)0101 0101 1010 1000(LSB) = 21928, Scale 400 => 21928/400 = 54.82
        # C87D  : Pressure, (MSB)1100 1000 0111 1101(LSB) = 51325, Scale 100, Bias 500 => 51325/100 + 500 = 1013.25
        # 0064  : AccelX, (MSB)0000 0000 0110 0100(LSB) = 100, Scale 1000 => 100/1000 = 0.1
        # FF9C  : AccelY, (MSB)1111 1111 1001 1100(LSB) = -100, Scale 1000 => -100/1000 = -0.1
        # 0000  : AccelZ, (MSB)0000 0000 0000 0000(LSB) = 0, Scale 1000 => 0/1000 = 0.0
        # 0578  : BatteryVoltage, (MSB)0000 0101 0111 1000(LSB), Shift 5, Bits 11 => (MSB)000 0010 1011(LSB), Scale 1000, Bias 1.6 => 43/1000 + 1.6 = 1.643
        # 78    : TxPower, (MSB)0111 1000(LSB), Bits 5 => (MSB)1 1000(LSB) = 24, Scale 0.5, Bias -40 => 24/0.5 - 40 = 8.0
        # 1234  : SeqNo, (MSB)0001 0010 0011 0100(LSB) = 4660

        self._test_parsing(
            b'\x05\x11\x94\x55\xA8\xC8\x7D\x00\x64\xFF\x9C\x00\x00\x05\x78\x10\x12\x34\x56\x78\x9A\xBC\xDE\xF0',
            {
                'temperature': {
                    'Temperature': 22.5,
                    'Humidity': 54.82,
                    'Pressure': 1013.25,
                    'BatteryVoltage': 1.643,
                    'TxPower': 8.0,
                },
                'movement': {
                    'AccelX': 0.1,
                    'AccelY': -0.1,
                    'AccelZ': 0.0,
                    'BatteryVoltage': 1.643,
                    'TxPower': 8.0,
                    'MovementCounter': 16,  # offset 15 = 0x10 in the fixture
                }
            }
        )

    def test_parsing_2(self):
        # 06 0F A0 55 A8 C8 7D 00 7B 01 9F 40 20 50 00 01 12 AA BB CC
        #
        # 06    : Device type
        # 0FA0  : Temperature, (MSB)0000 1111 1010 0000(LSB) = 4000, Scale 200 => 4000/200 = 20.0
        # 55A8  : Humidity, (MSB)0101 0101 1010 1000(LSB) = 21928, Scale 400 => 21928/400 = 54.82
        # C87D  : Pressure, (MSB)1100 1000 0111 1101(LSB) = 51325, Scale 100, Bias 500 => 51325/100 + 500 = 1013.25
        # 007B  : PM25, (MSB)0000 0000 0111 1011(LSB) = 123, Scale 10 => 123/10 = 12.3
        # 019F  : CO2, (MSB)0000 0001 1001 1111(LSB) = 415
        # 40    : VOC, (MSB)0100 0000(LSB) = 64
        # 20    : NOX, (MSB)0010 0000(LSB) = 32
        # 50    : Luminosity, (MSB)0101 0000(LSB) = 80, xlate => 31.8852806787366
        # 00    : Ignored
        # 01    : SeqNo, (MSB)0000 0001(LSB) = 1
        # 12    : Flags, (MSB)0001 0010(LSB) = 18
        #

        self._test_parsing(
            b'\x06\x0F\xA0\x55\xA8\xC8\x7D\x00\x7B\x01\x9F\x40\x20\x50\x00\x01\x12\xAA\xBB\xCC',
            {
                'temperature': {
                    'Temperature': 20.0,
                    'Humidity': 54.82,
                    'Pressure': 1013.25,
                    'PM25': 12.3,
                    'CO2': 415,
                    'VOC': 64,
                    'NOX': 32,
                    'Luminosity': 31.8852806787366,
                }
            }
        )

    def test_parsing_3(self):
        self._test_parsing(
            b'\x05\x06lP\xc6\xff\xff\x02\x8c\x03\x08\x00\x18\x7fvX+\xb5\xe1\x8cst\xd9\xda',
            {
                'temperature': {
                    'Temperature': 8.22,
                    'Humidity': 51.695,
                    # Pressure is raw 0xffff, the RAWv2 'not available'
                    # (a tag with no pressure sensor): dropped, where it
                    # was published as 1155.35 hPa before the marker was
                    # tested on the raw field.
                    'BatteryVoltage': 2.6189999999999998,
                    'TxPower': 4.0,
                },
                'movement': {
                    'AccelX': 0.652,
                    'AccelY': 0.776,
                    'AccelZ': 0.024,
                    'BatteryVoltage': 2.6189999999999998,
                    'TxPower': 4.0,
                    'MovementCounter': 88,  # offset 15 = 0x58 in the fixture
                }
            }
        )

    def test_parsing_4(self):
        self._test_parsing(
             b'\x05\x04"X@\xff\xff\x02\x94\x02\xfc\x00\x08{\x16dAI\xe1\x8cst\xd9\xda',
            {
                'temperature': {
                    'Temperature': 5.29,
                    'Humidity': 56.48,
                    # Pressure is raw 0xffff: dropped, as in test_parsing_3.
                    'BatteryVoltage': 2.584,
                    'TxPower': 4.0,
                },
                'movement': {
                    'AccelX': 0.66,
                    'AccelY': 0.764,
                    'AccelZ': 0.008,
                    'BatteryVoltage': 2.584,
                    'TxPower': 4.0,
                    'MovementCounter': 100,  # offset 15 = 0x64 in the fixture
                }
            }
        )

    # ------------------------------------------------------------------
    # Real RAWv2 (format 5) advertisements captured via `btmon` on a
    # production Cerbo GX, May 2026.  Each test pairs the real BLE
    # address with the byte-for-byte advertisement payload as it came
    # off the wire, and pins the parser output.
    # ------------------------------------------------------------------

    def test_capture_real_e211de042d38(self):
        # RuuviTag E2:11:DE:04:2D:38 — RAWv2 advertisement
        self.device = BleDeviceRuuvi('e211de042d38')
        self._test_parsing(
            bytes.fromhex('0510d634428f9603a40194ffeca6f65fbcfae211de042d38'),
            {
                'temperature': {
                    'Temperature': 21.55,
                    'Humidity': 33.445,
                    'Pressure': 867.5799999999999,
                    'BatteryVoltage': 2.935,
                    'TxPower': 4.0,
                },
                'movement': {
                    'AccelX': 0.932,
                    'AccelY': 0.404,
                    'AccelZ': -0.02,
                    'BatteryVoltage': 2.935,
                    'TxPower': 4.0,
                    'MovementCounter': 95,  # offset 15 = 0x5F
                }
            }
        )

    def test_capture_real_e07b72c3e2f8(self):
        # RuuviTag E0:7B:72:C3:E2:F8 — RAWv2 advertisement
        self.device = BleDeviceRuuvi('e07b72c3e2f8')
        self._test_parsing(
            bytes.fromhex('0512c42a818f9704000014ffd8a7168f31b9e07b72c3e2f8'),
            {
                'temperature': {
                    'Temperature': 24.02,
                    'Humidity': 27.2025,
                    'Pressure': 867.5899999999999,
                    'BatteryVoltage': 2.936,
                    'TxPower': 4.0,
                },
                'movement': {
                    'AccelX': 1.024,
                    'AccelY': 0.02,
                    'AccelZ': -0.04,
                    'BatteryVoltage': 2.936,
                    'TxPower': 4.0,
                    'MovementCounter': 143,  # offset 15 = 0x8F
                }
            }
        )

    def test_capture_real_f0ad5dba8b9d(self):
        # RuuviTag F0:AD:5D:BA:8B:9D — RAWv2 advertisement
        self.device = BleDeviceRuuvi('f0ad5dba8b9d')
        self._test_parsing(
            bytes.fromhex('05145921c18fc2030402a4ffc0a23601310af0ad5dba8b9d'),
            {
                'temperature': {
                    'Temperature': 26.045,
                    'Humidity': 21.6025,
                    'Pressure': 868.02,
                    'BatteryVoltage': 2.8970000000000002,
                    'TxPower': 4.0,
                },
                'movement': {
                    'AccelX': 0.772,
                    'AccelY': 0.676,
                    'AccelZ': -0.064,
                    'BatteryVoltage': 2.8970000000000002,
                    'TxPower': 4.0,
                    'MovementCounter': 1,  # offset 15 = 0x01
                }
            }
        )

    # ------------------------------------------------------------------
    # MovementCounter-based gating: only let AccelX/Y/Z through to the
    # publish layer when the tag's onboard interrupt has fired (counter
    # advanced) since the last ad we processed.
    # ------------------------------------------------------------------

    def test_movement_counter_unchanged_strips_accel(self):
        # Two ads with the SAME MovementCounter — second ad's role_data
        # should have AccelX/Y/Z stripped out by ``update_data`` so the
        # downstream ``_update_dbus_data`` doesn't poke vedbus with them.
        self.device = BleDeviceRuuvi('012345332211')
        ad = b'\x05\x11\x94\x55\xA8\xC8\x7D\x00\x64\xFF\x9C\x00\x00\x05\x78\x10\x12\x34\x56\x78\x9A\xBC\xDE\xF0'
        # _parse_manufacturer_data needs ``self.info`` populated with
        # the format-5 reg list, which happens in ``configure()``.
        self.device.configure(ad)
        self.device._load_configuration()

        first = self.device._parse_manufacturer_data(ad)
        second = self.device._parse_manufacturer_data(ad)

        # First ad: counter is "fresh" (no prior cached value) — accel
        # stays in the dict; the cache is now populated.
        movement_first = first['movement']
        self.device.update_data(None, movement_first)
        assert 'AccelX' in movement_first
        assert 'AccelY' in movement_first
        assert 'AccelZ' in movement_first
        assert movement_first['MovementCounter'] == 16

        # Second ad with same counter: accel stripped.
        movement_second = second['movement']
        self.device.update_data(None, movement_second)
        assert 'AccelX' not in movement_second
        assert 'AccelY' not in movement_second
        assert 'AccelZ' not in movement_second
        # MovementCounter itself stays — vedbus dedup will skip its emit
        # (same value), but the publisher still sees it for heartbeat.
        assert movement_second['MovementCounter'] == 16

    def test_movement_counter_advanced_passes_accel_through(self):
        # First ad has counter = 16; mutate byte 15 -> 17 for the second
        # ad so the cache miss-matches and AccelX/Y/Z stay in the dict.
        self.device = BleDeviceRuuvi('012345332211')
        base = bytearray(b'\x05\x11\x94\x55\xA8\xC8\x7D\x00\x64\xFF\x9C\x00\x00\x05\x78\x10\x12\x34\x56\x78\x9A\xBC\xDE\xF0')
        self.device.configure(bytes(base))
        self.device._load_configuration()
        first = self.device._parse_manufacturer_data(bytes(base))
        self.device.update_data(None, first['movement'])

        base[15] = 0x11  # counter advanced 16 -> 17
        second = self.device._parse_manufacturer_data(bytes(base))
        movement_second = second['movement']
        self.device.update_data(None, movement_second)

        assert movement_second['MovementCounter'] == 17
        assert 'AccelX' in movement_second
        assert 'AccelY' in movement_second
        assert 'AccelZ' in movement_second
