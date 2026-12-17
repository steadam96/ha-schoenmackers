"""Config flow for Schönmackers' generated Abfall.IO ICS calendars."""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util
from homeassistant.helpers.selector import (
    BooleanSelector,
    DateSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TimeSelector,
)

from .calendar_source import async_load_calendar
from .const import (
    CONF_DISTRICT,
    CONF_DISTRICT_ID,
    CONF_HOUSE_NUMBER,
    CONF_HOUSE_NUMBER_ID,
    CONF_MUNICIPALITY,
    CONF_MUNICIPALITY_ID,
    CONF_NOTIFY_ENTITIES,
    CONF_NOTIFY_PERSISTENT,
    CONF_NOTIFY_SERVICES,
    CONF_REMINDER_DAY_ENABLED,
    CONF_REMINDER_DAY_TIME,
    CONF_REMINDER_EVE_ENABLED,
    CONF_REMINDER_EVE_TIME,
    CONF_REMINDER_WASTE_TYPES,
    CONF_ROTATION_ENABLED,
    CONF_ROTATION_PARTY_COUNT,
    CONF_ROTATION_MY_PARTY,
    CONF_ROTATION_START_PARTY,
    CONF_ROTATION_MODE,
    CONF_ROTATION_START_DATE,
    CONF_ROTATION_WEEKDAY,
    CONF_STREET,
    CONF_STREET_ID,
    DEFAULT_DAY_TIME,
    DEFAULT_EVE_TIME,
    DOMAIN,
    UNKNOWN_WASTE,
    UNKNOWN_WASTE_KEY,
    WASTE_TYPES,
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


# notify.*-Dienste, die keine Geräte-/Kontaktziele sind
_IGNORED_NOTIFY_SERVICES = {"send_message", "persistent_notification"}


def _notify_service_names(hass: HomeAssistant) -> list[str]:
    """Names of the available notify services (e.g. mobile_app_pixel)."""
    return sorted(set(hass.services.async_services_for_domain("notify")) - _IGNORED_NOTIFY_SERVICES)


class SchoenmackersConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a multi-step address selection for Schönmackers."""

    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Options: reminders for the evening before and the pickup day."""
        return SchoenmackersOptionsFlow()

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
            events, source, _notes = await async_load_calendar(
                session,
                self._selection[CONF_MUNICIPALITY],
                dt_util.get_default_time_zone(),
                selections=api_selection,
                hints=tuple(
                    hint
                    for hint in (self._selection[CONF_DISTRICT], self._selection[CONF_STREET])
                    if hint
                ),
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

        address = " ".join(
            part
            for part in (self._selection[CONF_STREET], self._selection[CONF_HOUSE_NUMBER])
            if part
        )
        title = f"Schönmackers {self._selection[CONF_MUNICIPALITY]}" + (
            f" – {address}" if address else ""
        )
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


class SchoenmackersOptionsFlow(config_entries.OptionsFlow):
    """Configure pickup reminders."""

    async def async_step_init(self, user_input: dict | None = None):
        options = self.config_entry.options
        stored_services = list(options.get(CONF_NOTIFY_SERVICES) or [])
        service_names = sorted(set(_notify_service_names(self.hass)) | set(stored_services))

        waste_options = [
            {"value": key, "label": definition["name"]} for key, definition in WASTE_TYPES.items()
        ]
        waste_options.append({"value": UNKNOWN_WASTE_KEY, "label": UNKNOWN_WASTE["name"]})

        schema = vol.Schema(
            {
                vol.Optional(CONF_REMINDER_EVE_ENABLED): BooleanSelector(),
                vol.Optional(CONF_REMINDER_EVE_TIME): TimeSelector(),
                vol.Optional(CONF_REMINDER_DAY_ENABLED): BooleanSelector(),
                vol.Optional(CONF_REMINDER_DAY_TIME): TimeSelector(),
                vol.Optional(CONF_REMINDER_WASTE_TYPES): SelectSelector(
                    SelectSelectorConfig(
                        options=waste_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(CONF_NOTIFY_SERVICES): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": name, "label": f"notify.{name}"} for name in service_names
                        ],
                        multiple=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_NOTIFY_ENTITIES): EntitySelector(
                    EntitySelectorConfig(domain="notify", multiple=True)
                ),
                vol.Optional(CONF_NOTIFY_PERSISTENT): BooleanSelector(),
                vol.Optional(CONF_ROTATION_ENABLED): BooleanSelector(),
                vol.Optional(CONF_ROTATION_PARTY_COUNT): NumberSelector(
                    NumberSelectorConfig(min=2, max=20, step=1, mode=NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_ROTATION_MY_PARTY): SelectSelector(
                    SelectSelectorConfig(
                        options=[{"value": str(number), "label": f"Partei {number}"} for number in range(1, 21)],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_ROTATION_START_PARTY): SelectSelector(
                    SelectSelectorConfig(
                        options=[{"value": str(number), "label": f"Partei {number}"} for number in range(1, 21)],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_ROTATION_MODE): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": "monthly", "label": "Monatlich"},
                            {"value": "weekly", "label": "Wöchentlich"},
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_ROTATION_START_DATE): DateSelector(),
                vol.Optional(CONF_ROTATION_WEEKDAY): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": "0", "label": "Montag"},
                            {"value": "1", "label": "Dienstag"},
                            {"value": "2", "label": "Mittwoch"},
                            {"value": "3", "label": "Donnerstag"},
                            {"value": "4", "label": "Freitag"},
                            {"value": "5", "label": "Samstag"},
                            {"value": "6", "label": "Sonntag"},
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        suggested = {
            CONF_REMINDER_EVE_ENABLED: False,
            CONF_REMINDER_EVE_TIME: DEFAULT_EVE_TIME,
            CONF_REMINDER_DAY_ENABLED: False,
            CONF_REMINDER_DAY_TIME: DEFAULT_DAY_TIME,
            CONF_NOTIFY_PERSISTENT: False,
            CONF_ROTATION_ENABLED: False,
            CONF_ROTATION_PARTY_COUNT: 3,
            CONF_ROTATION_MY_PARTY: "1",
            CONF_ROTATION_START_PARTY: "1",
            CONF_ROTATION_MODE: "monthly",
            CONF_ROTATION_START_DATE: dt_util.now().date().isoformat(),
            CONF_ROTATION_WEEKDAY: "2",
            **options,
        }
        data_schema = self.add_suggested_values_to_schema(schema, suggested)
        if user_input is not None:
            if user_input.get(CONF_ROTATION_ENABLED):
                try:
                    party_count = int(user_input.get(CONF_ROTATION_PARTY_COUNT, suggested[CONF_ROTATION_PARTY_COUNT]))
                    my_party = int(user_input.get(CONF_ROTATION_MY_PARTY, suggested[CONF_ROTATION_MY_PARTY]))
                    start_party = int(user_input.get(CONF_ROTATION_START_PARTY, suggested[CONF_ROTATION_START_PARTY]))
                except (TypeError, ValueError):
                    party_count, my_party, start_party = 0, 0, 0
                if party_count < 2 or not (1 <= my_party <= party_count) or not (1 <= start_party <= party_count):
                    return self.async_show_form(
                        step_id="init",
                        data_schema=data_schema,
                        errors={"base": "invalid_rotation"},
                    )
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=data_schema,
        )
