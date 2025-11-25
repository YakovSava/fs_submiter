import tomli

from typing import Dict, Any


class ConfigManager:

    def __init__(self, config_path: str):
        """
        Initialize ConfigManager with path to TOML config

        Args:
            config_path (str): Path to .toml config file
        """
        self.config_path = config_path
        self._config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load and parse TOML config file"""
        with open(self.config_path, "rb") as f:
            return tomli.load(f)

    def get_config(self) -> Dict[str, Any]:
        """Return parsed config dictionary"""
        return self._config

    def get_value(self, key: str, default: Any = None) -> Any:
        """
        Get specific config value by key

        Args:
            key (str): Config key to retrieve
            default (Any): Default value if key not found

        Returns:
            Any: Config value or default
        """
        return self._config.get(key, default)

    def __getattr__(self, item):
        return self.get_value(item)