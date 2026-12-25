"""Adds config flow for OpenWebUI."""

from __future__ import annotations

from copy import deepcopy
import types
from types import MappingProxyType
from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    BooleanSelectorConfig,
    ObjectSelector,
    ObjectSelectorConfig,
    TemplateSelector,
    TemplateSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import OpenWebUIApiClient
from .const import (
    DOMAIN,
    LOGGER,
    MENU_OPTIONS,
    CONF_SERVICE_NAME,
    CONF_BASE_URL,
    CONF_API_KEY,
    CONF_TIMEOUT,
    CONF_MODEL,
    CONF_MODEL_PARAMETERS,
    CONF_LANGUAGE_CODE,
    CONF_SEARCH_ENABLED,
    CONF_SEARCH_SENTENCES,
    CONF_SEARCH_RESULT_PREFIX,
    CONF_STRIP_MARKDOWN,
    CONF_VERIFY_SSL,
    CONF_HEADERS,
    CONF_USE_SESSION_ID,
    CONF_USE_MODEL_TOOLS,
    DEFAULT_SERVICE_NAME,
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    DEFAULT_MODEL,
    DEFAULT_LANGUAGE_CODE,
    DEFAULT_SEARCH_ENABLED,
    DEFAULT_SEARCH_SENTENCES,
    DEFAULT_SEARCH_RESULT_PREFIX,
    DEFAULT_STRIP_MARKDOWN,
    DEFAULT_VERIFY_SSL,
    DEFAULT_USE_SESSION_ID,
    DEFAULT_USE_MODEL_TOOLS,
    MODEL_TOOLIDS,
    MODEL_FILTER,
    MODEL_KNOWLEDGE
)
from .exceptions import ApiClientError, ApiCommError, ApiTimeoutError


def _normalize_headers(headers: list[dict[str, Any]] | None) -> list[dict[str, str]]:
    """Normalize header entries, dropping rows without a name."""
    if not headers:
        return []
    normalized: list[dict[str, str]] = []
    for header in headers:
        if not isinstance(header, dict):
            continue
        name = str(header.get("name", "") or "").strip()
        if not name:
            continue
        normalized.append({"name": name, "value": str(header.get("value", "") or "")})
    return normalized


def openwebui_user_data_schema(
    defaults: MappingProxyType[str, Any] | None = None,
) -> vol.Schema:
    """Return the user/reconfigure data schema."""
    if defaults is None:
        defaults = types.MappingProxyType({})
    return vol.Schema(
        {
            vol.Required(
                CONF_SERVICE_NAME,
                default=defaults.get(CONF_SERVICE_NAME, DEFAULT_SERVICE_NAME),
            ): str,
            vol.Required(
                CONF_BASE_URL,
                default=defaults.get(CONF_BASE_URL, DEFAULT_BASE_URL),
            ): str,
            vol.Required(
                CONF_API_KEY,
                default=defaults.get(CONF_API_KEY, ""),
            ): TextSelector(
                TextSelectorConfig(
                    type=TextSelectorType.PASSWORD,
                ),
            ),
            vol.Required(
                CONF_TIMEOUT,
                default=defaults.get(CONF_TIMEOUT, DEFAULT_TIMEOUT),
            ): int,
            vol.Required(
                CONF_VERIFY_SSL,
                default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
            ): bool,
            vol.Optional(
                CONF_HEADERS,
                default=defaults.get(CONF_HEADERS, []),
            ): ObjectSelector(
                ObjectSelectorConfig(
                    multiple=True,
                    label_field="name",
                    fields={
                        "name": {
                            "label": "Header Name",
                            "selector": TextSelector(TextSelectorConfig()),
                        },
                        "value": {
                            "label": "Header Value",
                            "selector": TextSelector(
                                TextSelectorConfig(type=TextSelectorType.PASSWORD)
                            ),
                        },
                    },
                )
            ),
        }
    )


DEFAULT_OPTIONS = types.MappingProxyType(
    {
        CONF_TIMEOUT: DEFAULT_TIMEOUT,
        CONF_MODEL: DEFAULT_MODEL,
        CONF_SEARCH_ENABLED: DEFAULT_SEARCH_ENABLED,
        CONF_SEARCH_SENTENCES: DEFAULT_SEARCH_SENTENCES,
        CONF_SEARCH_RESULT_PREFIX: DEFAULT_SEARCH_RESULT_PREFIX,
        CONF_STRIP_MARKDOWN: DEFAULT_STRIP_MARKDOWN,
        CONF_USE_SESSION_ID: DEFAULT_USE_SESSION_ID,
    }
)


class OpenWebUIConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for OpenWebUI Conversation."""

    VERSION = 1

    async def _test_connection(self, user_input: dict[str, Any]) -> None:
        """Validate the connection and heartbeat with the supplied values."""
        client = OpenWebUIApiClient(
            base_url=cv.url_no_path(user_input[CONF_BASE_URL]),
            api_key=user_input[CONF_API_KEY],
            timeout=user_input[CONF_TIMEOUT],
            session=async_create_clientsession(self.hass),
            verify_ssl=user_input[CONF_VERIFY_SSL],
            extra_headers=_normalize_headers(user_input.get(CONF_HEADERS)),
        )
        response = await client.async_get_heartbeat()
        if not response:
            raise vol.Invalid("Invalid OpenWebUI server")

    def _build_data_and_options(
        self, user_input: dict[str, Any]
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Build the data and options dicts from user input."""
        data = {
            CONF_SERVICE_NAME: user_input[CONF_SERVICE_NAME],
            CONF_BASE_URL: user_input[CONF_BASE_URL],
            CONF_API_KEY: user_input[CONF_API_KEY],
            CONF_HEADERS: _normalize_headers(user_input.get(CONF_HEADERS)),
        }
        options = {
            CONF_TIMEOUT: user_input[CONF_TIMEOUT],
            CONF_VERIFY_SSL: user_input[CONF_VERIFY_SSL],
        }
        return data, options

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        if user_input is None:
            return self.async_show_form(
                step_id="user", data_schema=openwebui_user_data_schema()
            )

        # Search for duplicates with the same CONF_SERVICE_NAME value.
        for existing_entry in self._async_current_entries(include_ignore=False):
            if (
                existing_entry.data.get(CONF_SERVICE_NAME)
                == user_input[CONF_SERVICE_NAME]
            ):
                return self.async_abort(reason="already_configured")

        errors = {}
        try:
            await self._test_connection(user_input)
        except vol.Invalid:
            errors["base"] = "invalid_url"
        except ApiTimeoutError as exception:
            LOGGER.warning("Timeout connecting to OpenWebUI: %s", exception)
            errors["base"] = "timeout_connect"
        except ApiCommError as exception:
            LOGGER.warning("Could not connect to OpenWebUI: %s", exception)
            errors["base"] = "cannot_connect"
        except ApiClientError as exception:
            LOGGER.exception("Unexpected exception: %s", exception)
            errors["base"] = "unknown"
        else:
            data, options = self._build_data_and_options(user_input)
            return self.async_create_entry(
                title=f"OpenWebUI - {user_input[CONF_SERVICE_NAME]}",
                data=data,
                options=options,
            )

        return self.async_show_form(
            step_id="user", data_schema=openwebui_user_data_schema(), errors=errors
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle reconfiguration of an existing entry."""
        entry = self._get_reconfigure_entry()
        defaults = types.MappingProxyType(
            {
                CONF_SERVICE_NAME: entry.data.get(
                    CONF_SERVICE_NAME, DEFAULT_SERVICE_NAME
                ),
                CONF_BASE_URL: entry.data.get(CONF_BASE_URL, DEFAULT_BASE_URL),
                CONF_API_KEY: entry.data.get(CONF_API_KEY, ""),
                CONF_TIMEOUT: entry.options.get(CONF_TIMEOUT, DEFAULT_TIMEOUT),
                CONF_VERIFY_SSL: entry.options.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
                CONF_HEADERS: entry.data.get(CONF_HEADERS, []),
            }
        )

        if user_input is None:
            return self.async_show_form(
                step_id="reconfigure",
                data_schema=openwebui_user_data_schema(defaults),
            )

        errors = {}
        try:
            await self._test_connection(user_input)
        except vol.Invalid:
            errors["base"] = "invalid_url"
        except ApiTimeoutError as exception:
            LOGGER.warning("Timeout connecting to OpenWebUI: %s", exception)
            errors["base"] = "timeout_connect"
        except ApiCommError as exception:
            LOGGER.warning("Could not connect to OpenWebUI: %s", exception)
            errors["base"] = "cannot_connect"
        except ApiClientError as exception:
            LOGGER.exception("Unexpected exception: %s", exception)
            errors["base"] = "unknown"
        else:
            data, options = self._build_data_and_options(user_input)
            return self.async_update_reload_and_abort(
                entry,
                title=f"OpenWebUI - {user_input[CONF_SERVICE_NAME]}",
                data=data,
                options=options,
                reason="reconfigure_successful",
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=openwebui_user_data_schema(defaults),
            errors=errors,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return OpenWebUIOptionsFlow(config_entry)


class OpenWebUIOptionsFlow(config_entries.OptionsFlow):
    """OpenWebUI config flow options handler."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.options = deepcopy(dict(config_entry.options))
        self.temp_config_data = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        return self.async_show_menu(step_id="init", menu_options=MENU_OPTIONS)

    async def async_step_general_config(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage General Settings."""
        if user_input is not None:
            self.options.update(user_input)
            return self.async_create_entry(title="", data=self.options)

        schema = openwebui_schema_general_config(self.options)
        return self.async_show_form(
            step_id="general_config", data_schema=vol.Schema(schema)
        )

    async def async_step_model_config(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage Model Settings."""
        if user_input is not None:
            self.options.update(user_input)
            self.options[CONF_MODEL_PARAMETERS] = self.temp_config_data[self.options[CONF_MODEL]]
            return self.async_create_entry(title="", data=self.options)

        try:
            client = OpenWebUIApiClient(
                base_url=cv.url_no_path(self.config_entry.data[CONF_BASE_URL]),
                api_key=self.config_entry.data[CONF_API_KEY],
                timeout=self.options.get(CONF_TIMEOUT, DEFAULT_TIMEOUT),
                session=async_create_clientsession(self.hass),
                verify_ssl=self.options.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
                extra_headers=self.config_entry.data.get(CONF_HEADERS),
            )
            response = await client.async_get_models()
            models = response["data"]
        except ApiClientError as exception:
            LOGGER.exception("Unexpected exception: %s", exception)
            models = []

        model_parameters = {}
        for model in models:
            model_parameter = {}
            model_parameter[MODEL_TOOLIDS] = model['info']['meta']['toolIds']
            model_parameter[MODEL_KNOWLEDGE] = model['info']['meta']['knowledge']
            model_parameter[MODEL_FILTER] = model['filters']
            model_parameters[model["id"]] = model_parameter

        self.temp_config_data = model_parameters # store temporarily until the options are set permanently.

    
        schema = openwebui_schema_model_config(
            self.options, [model["id"] for model in models]
        )
        return self.async_show_form(
            step_id="model_config", data_schema=vol.Schema(schema)
        )

    async def async_step_search_config(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage Search Settings."""
        if user_input is not None:
            self.options.update(user_input)
            return self.async_create_entry(title="", data=self.options)

        schema = openwebui_schema_search_config(self.options)
        return self.async_show_form(
            step_id="search_config", data_schema=vol.Schema(schema)
        )


def openwebui_schema_general_config(options: MappingProxyType[str, Any]) -> dict:
    """Return a schema for general config."""
    if not options:
        options = DEFAULT_OPTIONS
    return {
        vol.Optional(
            CONF_TIMEOUT,
            description={"suggested_value": options.get(CONF_TIMEOUT, DEFAULT_TIMEOUT)},
            default=DEFAULT_TIMEOUT,
        ): int,
        vol.Optional(
            CONF_LANGUAGE_CODE,
            description={
                "suggested_value": options.get(
                    CONF_LANGUAGE_CODE, DEFAULT_LANGUAGE_CODE
                )
            },
            default=DEFAULT_LANGUAGE_CODE,
        ): TextSelector(TextSelectorConfig(multiline=False)),
        vol.Required(
            CONF_VERIFY_SSL,
            description={
                "suggested_value": options.get(
                    CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL
                )
            },
            default=DEFAULT_VERIFY_SSL,
        ): BooleanSelector(BooleanSelectorConfig())
    }

def openwebui_schema_model_config(
    options: MappingProxyType[str, Any], MODELS: []
) -> dict:
    """Return a schema for model config."""
    if not options:
        options = DEFAULT_OPTIONS
    return {
        vol.Required(
            CONF_MODEL,
            description={"suggested_value": options.get(CONF_MODEL, DEFAULT_MODEL)},
            default=DEFAULT_MODEL,
        ): SelectSelector(
            SelectSelectorConfig(
                options=MODELS,
                mode=SelectSelectorMode.DROPDOWN,
                custom_value=True,
                translation_key=CONF_MODEL,
                sort=True,
            )
        ),
        vol.Required(
            CONF_USE_SESSION_ID,
            description={
                "suggested_value": options.get(
                    CONF_USE_SESSION_ID, DEFAULT_USE_SESSION_ID
                )
            },
            default=DEFAULT_USE_SESSION_ID,
        ): BooleanSelector(BooleanSelectorConfig()),
        vol.Required(
            CONF_USE_MODEL_TOOLS,
            description={
                "suggested_value": options.get(
                    CONF_USE_MODEL_TOOLS, DEFAULT_USE_MODEL_TOOLS
                )
            },
            default=DEFAULT_USE_MODEL_TOOLS,
        ): BooleanSelector(BooleanSelectorConfig()),        
        vol.Required(
            CONF_STRIP_MARKDOWN,
            description={
                "suggested_value": options.get(
                    CONF_STRIP_MARKDOWN, DEFAULT_STRIP_MARKDOWN
                )
            },
            default=DEFAULT_STRIP_MARKDOWN,
        ): BooleanSelector(BooleanSelectorConfig())
    }

def openwebui_schema_search_config(options: MappingProxyType[str, Any]) -> dict:
    """Return a schema for search config."""
    if not options:
        options = DEFAULT_OPTIONS
    return {
        vol.Required(
            CONF_SEARCH_ENABLED,
            description={
                "suggested_value": options.get(
                    CONF_SEARCH_ENABLED, DEFAULT_SEARCH_ENABLED
                )
            },
            default=DEFAULT_SEARCH_ENABLED,
        ): BooleanSelector(BooleanSelectorConfig()),
        vol.Required(
            CONF_SEARCH_SENTENCES,
            description={
                "suggested_value": options.get(
                    CONF_SEARCH_SENTENCES, DEFAULT_SEARCH_SENTENCES
                )
            },
            default=DEFAULT_SEARCH_SENTENCES,
        ): TemplateSelector(TemplateSelectorConfig()),
        vol.Optional(
            CONF_SEARCH_RESULT_PREFIX,
            description={
                "suggested_value": options.get(
                    CONF_SEARCH_RESULT_PREFIX, DEFAULT_SEARCH_RESULT_PREFIX
                )
            },
            default=DEFAULT_SEARCH_RESULT_PREFIX,
        ): TextSelector(TextSelectorConfig(multiline=False)),
    }
