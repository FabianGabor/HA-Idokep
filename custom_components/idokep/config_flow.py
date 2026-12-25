"""Config flow for Időkép."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import IdokepApiClient, IdokepApiClientCommunicationError, Page
from .const import CONF_LOCATION, DOMAIN, LOGGER
from .entity import location_unique_id
from .parser import IdokepParseError, location_matches, parse_current

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_LOCATION): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)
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
