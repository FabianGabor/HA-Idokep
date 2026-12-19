"""Constants for idokep."""

from datetime import timedelta
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

NAME = "Időkép"
DOMAIN = "idokep"
ATTRIBUTION = "Adatforrás: Időkép (https://www.idokep.hu/)"

CONF_LOCATION = "location"

# The current conditions page is polled every cycle; forecasts change less often.
UPDATE_INTERVAL = timedelta(minutes=15)
HOURLY_REFRESH_INTERVAL = timedelta(minutes=30)
DAILY_REFRESH_INTERVAL = timedelta(minutes=60)
