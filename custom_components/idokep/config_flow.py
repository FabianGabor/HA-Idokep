"""Config flow for Időkép."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlowWithReload,
    SubentryFlowResult,
)
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_RADIUS
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import IdokepApiClient, IdokepApiClientCommunicationError, Page
from .const import (
    CONF_LOCATION,
    CONF_PRIORITY,
    CONF_USER,
    DOMAIN,
    LOGGER,
    SUBENTRY_STATION,
)
from .entity import location_unique_id
from .observations import observation_area
from .parser import (
    IdokepParseError,
    IdokepStationNotFoundError,
    location_matches,
    parse_current,
)
from .stations import async_fetch_station, station_user

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import IdokepConfigEntry

DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_LOCATION): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)
        )
    }
)

STATION_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_USER): selector.TextSelector()}
)
STATION_ORDER_SCHEMA = probatio.Schema(
    {
        probatio.Optional(CONF_PRIORITY): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1, max=99, step=1, mode=selector.NumberSelectorMode.BOX
            )
        )
    }
)

CONF_AREA = "area"
OPTIONS_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_AREA): selector.LocationSelector(
            selector.LocationSelectorConfig(radius=True, icon="mdi:map-marker-radius")
        )
    }
)


async def async_resolve_location(hass: HomeAssistant, location: str) -> str:
    """Return the name of the place Időkép serves for the location."""
    client = IdokepApiClient(async_get_clientsession(hass), location)
    html = await client.async_get_page(Page.CURRENT)
    current = await hass.async_add_executor_job(parse_current, html, None)
    resolved: str = current["location_name"]
    return resolved


class IdokepFlowHandler(ConfigFlow, domain=DOMAIN):
    """Config flow for Időkép."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: IdokepConfigEntry,  # noqa: ARG004
    ) -> IdokepOptionsFlow:
        """Return the options flow."""
        return IdokepOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls,
        config_entry: IdokepConfigEntry,  # noqa: ARG003
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the flows that add something to a location."""
        return {SUBENTRY_STATION: IdokepStationFlow}

    async def _async_validate(self, location: str) -> tuple[str, dict[str, str]]:
        """Return the name Időkép resolved the location to and the form errors."""
        resolved = ""
        errors: dict[str, str] = {}
        try:
            resolved = await async_resolve_location(self.hass, location)
        except IdokepApiClientCommunicationError:
            errors["base"] = "cannot_connect"
        except IdokepParseError:
            errors["base"] = "cannot_read_data"
        except Exception:  # noqa: BLE001
            LOGGER.exception("Unexpected error while validating %s", location)
            errors["base"] = "unknown"
        else:
            if not location_matches(location, resolved):
                errors[CONF_LOCATION] = "invalid_location"
        return resolved, errors

    def _location_is_configured(self, location: str) -> bool:
        """Check locations whose older unique ID was based on an alias."""
        return any(
            location_matches(location, entry.data.get(CONF_LOCATION))
            for entry in self._async_current_entries()
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        resolved = ""
        errors: dict[str, str] = {}
        if user_input is not None:
            location = user_input[CONF_LOCATION].strip()
            await self.async_set_unique_id(location_unique_id(location))
            self._abort_if_unique_id_configured()
            if self._location_is_configured(location):
                return self.async_abort(reason="already_configured")
            resolved, errors = await self._async_validate(location)
            if not errors:
                return self.async_create_entry(
                    title=resolved,
                    data={CONF_LOCATION: resolved},
                    description_placeholders={"location": resolved},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(DATA_SCHEMA, user_input),
            errors=errors,
            description_placeholders={"resolved": resolved},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the location of an existing entry."""
        entry = self._get_reconfigure_entry()
        resolved = ""
        errors: dict[str, str] = {}
        if user_input is not None:
            location = user_input[CONF_LOCATION].strip()
            same_location = location_matches(location, entry.data.get(CONF_LOCATION))
            unique_id = (
                entry.unique_id
                if same_location and entry.unique_id
                else location_unique_id(location)
            )
            if unique_id != entry.unique_id:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                if not same_location and self._location_is_configured(location):
                    return self.async_abort(reason="already_configured")
            resolved, errors = await self._async_validate(location)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=unique_id,
                    title=resolved,
                    data_updates={CONF_LOCATION: resolved},
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                DATA_SCHEMA, user_input or dict(entry.data)
            ),
            errors=errors,
            description_placeholders={"resolved": resolved},
        )


class IdokepOptionsFlow(OptionsFlowWithReload):
    """Choose the area of the observations on the map."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the centre and the radius on a map."""
        if user_input is not None:
            return self.async_create_entry(data=user_input[CONF_AREA])
        latitude, longitude, radius = observation_area(self.hass, self.config_entry)
        area = {
            CONF_LATITUDE: latitude,
            CONF_LONGITUDE: longitude,
            CONF_RADIUS: radius,
        }
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, {CONF_AREA: area}
            ),
        )


class IdokepStationFlow(ConfigSubentryFlow):
    """Add the weather station of an Időkép user, or change its place in the order."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Ask for the user name and check that it has a station."""
        errors: dict[str, str] = {}
        if user_input is not None:
            user = station_user(user_input[CONF_USER])
            try:
                station = await async_fetch_station(self.hass, user)
            except IdokepApiClientCommunicationError:
                errors["base"] = "cannot_connect"
            except IdokepStationNotFoundError:
                errors[CONF_USER] = "station_not_found"
            except IdokepParseError:
                errors["base"] = "cannot_read_data"
            except Exception:  # noqa: BLE001
                LOGGER.exception("Unexpected error while validating station %s", user)
                errors["base"] = "unknown"
            else:
                station_id = station["station_id"]
                if any(
                    subentry.unique_id == station_id
                    for subentry in self._get_entry().subentries.values()
                ):
                    return self.async_abort(reason="already_configured")
                place = station["place"]
                return self.async_create_entry(
                    title=f"{place} ({user})" if place else user,
                    data={CONF_USER: user},
                    unique_id=station_id,
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STATION_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Set which station is preferred for the common sensors."""
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            data = {CONF_USER: subentry.data[CONF_USER]}
            if (priority := user_input.get(CONF_PRIORITY)) is not None:
                data[CONF_PRIORITY] = int(priority)
            return self.async_update_and_abort(self._get_entry(), subentry, data=data)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STATION_ORDER_SCHEMA, subentry.data
            ),
            description_placeholders={"station": subentry.title},
        )
