"""
Model-agnostic constants for xiaomi_vacuum.

Everything that varies between the supported vacuums lives in :mod:`.spec`.
"""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "xiaomi_vacuum"

CONF_HOST = "host"
CONF_TOKEN = "token"  # noqa: S105
CONF_NAME = "name"
CONF_CLOUD_COUNTRY = "cloud_country"
CONF_CLOUD_SSECURITY = "cloud_ssecurity"
CONF_CLOUD_SERVICE_TOKEN = "cloud_service_token"  # noqa: S105
CONF_CLOUD_USER_ID = "cloud_user_id"
CONF_CLOUD_PASS_TOKEN = "cloud_pass_token"  # noqa: S105
CONF_CLOUD_DEVICE_ID = "cloud_device_id"
CONF_DEVICE_INFO = "device_info"
CONF_CLOUD_DEVICE = "cloud_device"

# Xiaomi cloud server regions the account can live in. The device is only found
# on the server matching its region, so the user picks this at setup. Codes map
# to `_api_url` hosts (e.g. "de" -> https://de.api.io.mi.com). Friendly labels
# live in translations under `selector.cloud_country.options`.
CLOUD_REGIONS: tuple[str, ...] = ("de", "us", "cn", "ru", "sg", "i2", "tw")
DEFAULT_CLOUD_REGION = "us"

# Vacuum models discovered in the cloud are matched by this prefix, plus any
# other model with a spec in `spec.MODELS` (see config_flow). Adding a new
# model means adding a `ModelSpec` entry there.
VACUUM_MODEL_PREFIX = "xiaomi.vacuum."
