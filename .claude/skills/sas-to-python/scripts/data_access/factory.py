"""Factory for creating DataLayer instances from configuration.

Usage:
    from data_access import create_data_layer

    # From a config dict (typically loaded from config.yaml)
    dl = create_data_layer({
        "type": "file",
        "base_path": "/data/sas_migration",
        "default_format": "csv",
    })

    # Or with a YAML file
    import yaml
    with open("config.yaml") as f:
        cfg = yaml.safe_load(f)
    dl = create_data_layer(cfg["data_layer"])
"""

from __future__ import annotations

import logging

from .base import DataLayer

logger = logging.getLogger(__name__)

# Registry mapping type names to (module_path, class_name).
# Using lazy imports so that backend-specific dependencies (e.g.
# google-cloud-bigquery, oracledb, pyodbc) are only imported when
# the corresponding backend is actually requested.
_BACKEND_REGISTRY: dict[str, tuple[str, str]] = {
    "file": ("data_access.file_backend", "FileDataLayer"),
    "bigquery": ("data_access.bigquery_backend", "BigQueryDataLayer"),
    "oracle": ("data_access.oracle_backend", "OracleDataLayer"),
    "mssql": ("data_access.mssql_backend", "MSSQLDataLayer"),
}


def create_data_layer(config: dict) -> DataLayer:
    """Create a DataLayer from a configuration dict.

    The ``"type"`` key selects the backend; remaining keys are passed
    as constructor kwargs.

    Args:
        config: Dict with at least a ``"type"`` key.  Valid types:
            ``"file"``, ``"bigquery"``, ``"oracle"``, ``"mssql"``.

    Returns:
        An initialised DataLayer subclass instance.

    Raises:
        ValueError: If the type is unknown.
        ImportError: If the backend's dependencies are missing.

    Example::

        dl = create_data_layer({
            "type": "bigquery",
            "project": "my-project",
            "default_dataset": "my_dataset",
        })
    """
    config = dict(config)  # shallow copy so we don't mutate the caller's dict
    backend_type = config.pop("type", None)

    if backend_type is None:
        raise ValueError("Config must include a 'type' key (file, bigquery, oracle, mssql)")

    backend_type = backend_type.lower().strip()
    if backend_type not in _BACKEND_REGISTRY:
        raise ValueError(
            f"Unknown data layer type {backend_type!r}. "
            f"Valid types: {', '.join(sorted(_BACKEND_REGISTRY))}"
        )

    module_path, class_name = _BACKEND_REGISTRY[backend_type]

    # Lazy import of the concrete backend module
    import importlib

    mod = importlib.import_module(f".{module_path.split('.')[-1]}", package="data_access")
    cls = getattr(mod, class_name)

    logger.info("Creating %s with config: %s", class_name, {k: v for k, v in config.items() if k != "password"})
    return cls(**config)


def register_backend(type_name: str, module_path: str, class_name: str) -> None:
    """Register a custom backend so it can be created via ``create_data_layer``.

    Example::

        register_backend("snowflake", "my_backends.snowflake", "SnowflakeDataLayer")
        dl = create_data_layer({"type": "snowflake", "account": "..."})
    """
    _BACKEND_REGISTRY[type_name.lower().strip()] = (module_path, class_name)
    logger.info("Registered custom backend: %s → %s.%s", type_name, module_path, class_name)
