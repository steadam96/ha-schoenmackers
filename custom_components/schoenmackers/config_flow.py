"""Config flow for Schönmackers' generated Abfall.IO ICS calendars."""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .calendar_source import async_load_calendar
from .const import (
    CONF_DISTRICT,
    CONF_DISTRICT_ID,
    CONF_HOUSE_NUMBER,
    CONF_HOUSE_NUMBER_ID,
    CONF_MUNICIPALITY,
    CONF_MUNICIPALITY_ID,
    CONF_STREET,
    CONF_STREET_ID,
    DOMAIN,
)
from .abfall_io import async_get_municipality_options, async_get_next_options

_LOGGER = logging.getLogger(__name__)


def _selection_schema(field: str, options) -> vol.Schema:
    """Create a translated dropdown from live Abfall.IO choices."""
    return vol.Schema(
        {
            vol.Required(field): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        {"label": option.label, "value": option.value}
                        for option in options
                    ],
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


class SchoenmackersConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a multi-step address selection for Schönmackers."""

    VERSION = 2

    def __init__(self) -> None:
        self._selection: dict[str, str] = {}
        self._current_option_objects = []

    async def async_step_user(self, user_input: dict | None = None):
        session = async_get_clientsession(self.hass)
        errors: dict[str, str] = {}
        try:
            options = await async_get_municipality_options(session)
        except Exception as err:  # noqa: BLE001 - show connectivity errors in the flow
            _LOGGER.warning("Schönmackers-Gemeindeliste konnte nicht geladen werden: %s", err)
            return self.async_abort(reason="cannot_connect")

        self._current_option_objects = options
        if not options:
            return self.async_abort(reason="no_options")
        if user_input is not None:
            value = user_input[CONF_MUNICIPALITY_ID]
            label = next((option.label for option in options if option.value == value), None)
            if label is None:
                errors["base"] = "invalid_selection"
            else:
                self._selection[CONF_MUNICIPALITY_ID] = value
                self._selection[CONF_MUNICIPALITY] = label
                return await self.async_step_district()

        return self.async_show_form(
            step_id="user",
            data_schema=_selection_schema(CONF_MUNICIPALITY_ID, options),
            errors=errors,
        )

    async def _show_dynamic_step(
        self,
        step_id: str,
        config_field: str,
        api_target_field: str,
        prior_api_selections: dict[str, str],
        user_input: dict | None,
        next_step,
    ):
        session = async_get_clientsession(self.hass)
        errors: dict[str, str] = {}
        try:
            options = await async_get_next_options(
                session, prior_api_selections, api_target_field
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning(
                "Schönmackers-Auswahlliste %s konnte nicht geladen werden: %s",
                api_target_field,
                err,
            )
            return self.async_abort(reason="cannot_connect")

        self._current_option_objects = options
        if not options:
            return self.async_abort(reason="no_options")
        if user_input is not None:
            value = user_input[config_field]
            label = next((option.label for option in options if option.value == value), None)
            if label is None:
                errors["base"] = "invalid_selection"
            else:
                self._selection[config_field] = value
                label_key = {
                    CONF_DISTRICT_ID: CONF_DISTRICT,
                    CONF_STREET_ID: CONF_STREET,
                    CONF_HOUSE_NUMBER_ID: CONF_HOUSE_NUMBER,
                }[config_field]
                self._selection[label_key] = label
                return await next_step()

        return self.async_show_form(
            step_id=step_id,
            data_schema=_selection_schema(config_field, options),
            errors=errors,
        )

    async def async_step_district(self, user_input: dict | None = None):
        prior = {"f_id_kommune": self._selection[CONF_MUNICIPALITY_ID]}
        return await self._show_dynamic_step(
            "district", CONF_DISTRICT_ID, "f_id_bezirk", prior,
            user_input, self.async_step_street,
        )

    async def async_step_street(self, user_input: dict | None = None):
        prior = {
            "f_id_kommune": self._selection[CONF_MUNICIPALITY_ID],
            "f_id_bezirk": self._selection[CONF_DISTRICT_ID],
        }
        return await self._show_dynamic_step(
            "street", CONF_STREET_ID, "f_id_strasse", prior,
            user_input, self.async_step_house_number,
        )

    async def async_step_house_number(self, user_input: dict | None = None):
        prior = {
            "f_id_kommune": self._selection[CONF_MUNICIPALITY_ID],
            "f_id_bezirk": self._selection[CONF_DISTRICT_ID],
            "f_id_strasse": self._selection[CONF_STREET_ID],
        }

        async def finish():
            return await self._async_finish_setup()

        return await self._show_dynamic_step(
            "house_number", CONF_HOUSE_NUMBER_ID, "f_id_strasse_hnr",
            prior, user_input, finish,
        )

    async def _async_finish_setup(self):
        session = async_get_clientsession(self.hass)
        api_selection = {
            "f_id_kommune": self._selection[CONF_MUNICIPALITY_ID],
            "f_id_bezirk": self._selection[CONF_DISTRICT_ID],
            "f_id_strasse": self._selection[CONF_STREET_ID],
            "f_id_strasse_hnr": self._selection[CONF_HOUSE_NUMBER_ID],
        }
        unique_id = "_".join(api_selection.values())
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured()

        try:
            events, source = await async_load_calendar(
                session,
                self._selection[CONF_MUNICIPALITY],
                ZoneInfo(self.hass.config.time_zone),
                selections=api_selection,
            )
            if not events:
                raise ValueError("Der Kalender enthält keine Abholtermine.")
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning(
                "Kalender für Gemeinde %s konnte nicht geladen werden (%s): %s",
                self._selection[CONF_MUNICIPALITY],
                type(err).__name__,
                err,
            )
            return self.async_show_form(
                step_id="house_number",
                data_schema=_selection_schema(
                    CONF_HOUSE_NUMBER_ID, self._current_option_objects
                ),
                errors={"base": "calendar_unavailable"},
            )

        title = f"Schönmackers – {self._selection[CONF_MUNICIPALITY]}"
        data = {
            CONF_MUNICIPALITY: self._selection[CONF_MUNICIPALITY],
            CONF_MUNICIPALITY_ID: self._selection[CONF_MUNICIPALITY_ID],
            CONF_DISTRICT: self._selection[CONF_DISTRICT],
            CONF_DISTRICT_ID: self._selection[CONF_DISTRICT_ID],
            CONF_STREET: self._selection[CONF_STREET],
            CONF_STREET_ID: self._selection[CONF_STREET_ID],
            CONF_HOUSE_NUMBER: self._selection[CONF_HOUSE_NUMBER],
            CONF_HOUSE_NUMBER_ID: self._selection[CONF_HOUSE_NUMBER_ID],
            "source": source,
        }
        return self.async_create_entry(title=title, data=data)
