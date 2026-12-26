"""Constants for idokep."""

from datetime import timedelta
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

NAME = "Időkép"
DOMAIN = "idokep"
ATTRIBUTION = "Adatforrás: Időkép (https://www.idokep.hu/)"

CONF_LOCATION = "location"

# A weather station of an Időkép user is a subentry of a location.
SUBENTRY_STATION = "station"
CONF_USER = "user"
# Position of the station when several measure the same value; the lowest is first.
CONF_PRIORITY = "priority"

# The current conditions page is polled every cycle; forecasts change less often.
UPDATE_INTERVAL = timedelta(minutes=15)
# The map data changes all the time and may be cached for 5 minutes.
OBSERVATION_UPDATE_INTERVAL = timedelta(minutes=5)
# Alerts can be raised at any time, so they are as fresh as the current conditions.
ALERTS_REFRESH_INTERVAL = UPDATE_INTERVAL
STATION_UPDATE_INTERVAL = timedelta(minutes=10)
HOURLY_REFRESH_INTERVAL = timedelta(minutes=30)
DAILY_REFRESH_INTERVAL = timedelta(minutes=60)

# The radar is only downloaded while it is viewed; Időkép renews it every 5 minutes.
RADAR_IMAGE_URL = "https://www.idokep.hu/radar/radar0.jpg"
RADAR_VIDEO_URL = "https://cdn.idokep.hu/radar/radar.mp4"
# Időkép squeezes the still image; the video shows the same area undistorted.
RADAR_SQUEEZED_SIZE = (840, 626)
RADAR_SIZE = (970, 648)
RADAR_REFRESH_INTERVAL = timedelta(minutes=5)
RADAR_MAX_AGE = timedelta(minutes=30)
RADAR_FRAMES_PER_SECOND = 5

# Observations of the last hour or so on the Időkép map, all of Hungary in one file.
OBSERVATIONS_URL = "https://www.idokep.hu/terkep/hu/idokep_data.json"
DEFAULT_OBSERVATION_RADIUS = 80_000
