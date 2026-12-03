from ble_role import BleRole
from ve_types import *
import logging

class BleRoleTemperature(BleRole):
    """
    Temperature sensor role class.
    Device claiming this role must provide a 'Temperature' item, can provide a 'Humidity' item as well.
    """

    NAME = 'temperature'

    TEMPERATURE_TYPES = {
        0: 'Battery',
        1: 'Fridge',
        2: 'Generic',
        3: 'Room',
        4: 'Outdoor',
        5: 'WaterHeater',
        6: 'Freezer'
    }

    def __init__(self, config: dict = None):
        super().__init__(config)

        self.info.update(
            {
                'name': 'temperature',
                'dev_instance': 20,
                'settings': [
                    {
                        'name': 'TemperatureType',
                        'props': {
                            'type': VE_SN32,
                            'def': 2,
                            'min': 0,
                            'max': 6
                        }
                    },
                    {
                        'name': 'Offset',
                        'props': {
                            'type': VE_SN32,
                            'def': 0,
                            'min': -100,
                            'max': 100
                        },
                        'onchange': self.offset_update
                    },
                ],
            },
        )
        self._raw_temp = 0

    def update_data(self, role_service, sensor_data: dict):
        # An advert whose temperature is the invalid marker carries no
        # Temperature: the path keeps its last value (BleDevice holds it
        # for MARKER_HOLD_SECONDS), so keep the raw reading behind it too.
        # A failed sensor sends this on every advert, so it is not a warning.
        temperature = sensor_data.get('Temperature', None)
        if temperature is None:
            logging.debug(f"{self._plog} no Temperature in this advert")
            return
        # Keeping track of sensor latest value for offset updates
        self._raw_temp = temperature

        # Apply offset to temperature value
        if (offset := role_service['Offset']):
            sensor_data['Temperature'] = self._raw_temp + offset

    def offset_update(self, role_service, new_value):
        # Nothing to re-offset while the path shows no reading: before the
        # first advert, or once a marker hold has expired it to invalid.
        if role_service['Temperature'] is None:
            return
        role_service['Temperature'] = self._raw_temp + new_value
