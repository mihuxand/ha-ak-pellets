"""Config and options flow for the AK Pellets integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.helpers import selector

from .const import (
    CONF_DISTRICTS,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DISTRICTS,
    DOMAIN,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
    NAME,
)


def _schema(current: dict[str, Any]) -> vol.Schema:
    """Build the settings schema."""
    return vol.Schema(
        {
            vol.Optional(
                CONF_DISTRICTS,
                default=list(current.get(CONF_DISTRICTS) or []),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=DISTRICTS,
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_UPDATE_INTERVAL,
                default=int(current.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=MIN_UPDATE_INTERVAL,
                    max=MAX_UPDATE_INTERVAL,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                    unit_of_measurement="h",
                )
            ),
        }
    )


def _settings_from_input(user_input: dict[str, Any]) -> dict[str, Any]:
    """Normalise user input into stored settings."""
    districts = user_input.get(CONF_DISTRICTS) or []
    if isinstance(districts, str):
        districts = [districts]
    return {
        CONF_DISTRICTS: [district for district in districts if district in DISTRICTS],
        CONF_UPDATE_INTERVAL: int(
            user_input.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        ),
    }


class AkPelletsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial configuration."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user step."""
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=_schema({}))

        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=NAME,
            data={},
            options=_settings_from_input(user_input),
        )

    @staticmethod
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return AkPelletsOptionsFlow()


class AkPelletsOptionsFlow(OptionsFlow):
    """Handle options updates."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage integration options."""
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            return self.async_create_entry(
                title="", data=_settings_from_input(user_input)
            )

        return self.async_show_form(step_id="init", data_schema=_schema(current))
