"""Weather platform for idokep."""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Any

from homeassistant.components.weather import (
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_SUNNY,
    Forecast,
    SingleCoordinatorWeatherEntity,
)
from homeassistant.components.weather.const import WeatherEntityFeature
from homeassistant.const import (
    UnitOfPrecipitationDepth,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import callback
from homeassistant.helpers import sun
from homeassistant.util import dt as dt_util

from .const import CONF_LOCATION
from .coordinator import IdokepDataUpdateCoordinator
from .entity import IdokepEntity, weather_unique_id

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .data import IdokepConfigEntry

PARALLEL_UPDATES = 0

_FORECAST_KEYS: dict[str, str] = {
    "temperature": "native_temperature",
    "templow": "native_templow",
    "precipitation": "native_precipitation",
    "condition": "condition",
    "precipitation_probability": "precipitation_probability",
    "wind_speed": "native_wind_speed",
    # Not a Home Assistant field: the strength in the words of Időkép.
    "wind_description": "wind_description",
    "wind_bearing": "wind_bearing",
}


def to_forecast(items: list[dict[str, Any]] | None) -> list[Forecast] | None:
    """Convert parsed forecast items to Home Assistant forecasts."""
    if not items:
        return None
    forecasts: list[Forecast] = []
    for item in items:
        forecast = Forecast(datetime=item["datetime"])
        for key, target in _FORECAST_KEYS.items():
            if (value := item.get(key)) is not None:
                forecast[target] = value  # type: ignore[literal-required]
        forecasts.append(forecast)
    return forecasts


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: IdokepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the weather entity."""
    async_add_entities([IdokepWeatherEntity(entry.runtime_data.coordinator)])


class IdokepWeatherEntity(
    IdokepEntity, SingleCoordinatorWeatherEntity[IdokepDataUpdateCoordinator]
):
    """Időkép weather entity: the main entity of the device."""

    _attr_name = None
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS
    _attr_native_wind_speed_unit = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_supported_features = (
        WeatherEntityFeature.FORECAST_DAILY | WeatherEntityFeature.FORECAST_HOURLY
    )
    _unrecorded_attributes = frozenset({"short_forecast"})

    def __init__(self, coordinator: IdokepDataUpdateCoordinator) -> None:
        """Initialize the weather entity."""
        super().__init__(coordinator)
        location: str = coordinator.config_entry.data[CONF_LOCATION]
        self._attr_unique_id = weather_unique_id(
            coordinator.config_entry.entry_id, location
        )

    @property
    def native_temperature(self) -> float | None:
        """Return the current temperature."""
        return self.coordinator.data.get("temperature")

    @property
    def condition(self) -> str | None:
        """Return the current condition."""
        condition = self.coordinator.data.get("condition")
        if condition == ATTR_CONDITION_SUNNY and not sun.is_up(self.hass):
            return ATTR_CONDITION_CLEAR_NIGHT
        return condition

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra attributes kept for backwards compatibility."""
        data = self.coordinator.data
        return {
            "precipitation": data.get("precipitation"),
            "precipitation_probability": self._next_hour_probability(),
            "short_forecast": data.get("short_forecast"),
        }

    def _next_hour_probability(self) -> int | None:
        cutoff = dt_util.utcnow() - dt.timedelta(hours=1)
        for item in self.coordinator.data.get("hourly_forecast") or []:
            if dt.datetime.fromisoformat(item["datetime"]) > cutoff:
                probability: int | None = item.get("precipitation_probability")
                return probability
        return None

    @callback
    def _async_forecast_hourly(self) -> list[Forecast] | None:
        """Return the hourly forecast."""
        return to_forecast(self.coordinator.data.get("hourly_forecast"))

    @callback
    def _async_forecast_daily(self) -> list[Forecast] | None:
        """Return the daily forecast."""
        return to_forecast(self.coordinator.data.get("daily_forecast"))
