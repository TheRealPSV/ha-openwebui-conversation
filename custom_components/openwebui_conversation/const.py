"""Constants for openwebui_conversation."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

NAME = "OpenWebUI Conversation"
DOMAIN = "openwebui_conversation"

DO_SEARCH_INTENT = "DoSearch"

MENU_OPTIONS = ["general_config", "model_config", "search_config"]

CONF_SERVICE_NAME = "service_name"
CONF_BASE_URL = "base_url"
CONF_API_KEY = "api_key"
CONF_TIMEOUT = "timeout"
CONF_MODEL = "chat_model"
CONF_LANGUAGE_CODE = "lang_code"
CONF_SEARCH_ENABLED = "search_enabled"
CONF_SEARCH_SENTENCES = "search_sentences"
CONF_SEARCH_RESULT_PREFIX = "search_result_prefix"
CONF_STRIP_MARKDOWN = "strip_markdown"
CONF_VERIFY_SSL = "verify_ssl"
CONF_HEADERS = "headers"
CONF_USE_SESSION_ID = "use_session_id"
CONF_USE_MODEL_TOOLS = "use_model_tools"

DEFAULT_SERVICE_NAME = "OpenWebUI"
DEFAULT_BASE_URL = "http://openwebui.homeassistant.local"
DEFAULT_TIMEOUT = 60
DEFAULT_MODEL = "llama2:latest"
DEFAULT_LANGUAGE_CODE = "en"
DEFAULT_SEARCH_ENABLED = False
DEFAULT_SEARCH_SENTENCES = """look up {query}
search [the web | the internet] for {query}"""
DEFAULT_SEARCH_RESULT_PREFIX = "Based on a search of the internet: "
DEFAULT_STRIP_MARKDOWN = False
DEFAULT_VERIFY_SSL = True
DEFAULT_USE_SESSION_ID = True
DEFAULT_USE_MODEL_TOOLS = True

# constants related to the model parametes like tools, knowledge etc.
CONF_MODEL_PARAMETERS = "model_parameters"
MODEL_TOOLIDS = "model_toolids"
MODEL_KNOWLEDGE = "model_knowledge"
MODEL_FILTER = "model_filter"