"""Package metadata constants decoupled from server initialization."""
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version

PACKAGE_NAME = "mysql-readonly-dba-mcp"
FALLBACK_VERSION = "1.5.0"


def get_version() -> str:
    """Return the installed package version, falling back when running from source."""
    try:
        return package_version(PACKAGE_NAME)
    except PackageNotFoundError:
        return FALLBACK_VERSION
