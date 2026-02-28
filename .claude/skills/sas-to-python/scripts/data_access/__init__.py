"""Unified data access layer for SAS-to-Python conversions.

Provides a common interface for reading/writing DataFrames across
file-based sources (CSV, JSON, Parquet) and database systems
(BigQuery, Oracle, MSSQL).

Quick start:
    from data_access import create_data_layer

    # File-based
    dl = create_data_layer({"type": "file", "base_path": "/data"})
    df = dl.read_table("sales")

    # BigQuery
    dl = create_data_layer({"type": "bigquery", "project": "my-proj"})
    df = dl.read_table("dataset.table")

Class hierarchy:
    DataLayer               — universal read/write/exists/list
    ├── FileDataLayer       — CSV, JSON, Parquet files
    └── DatabaseDataLayer   — adds SQL query/get_scalar/get_list
        ├── BigQueryDataLayer
        ├── OracleDataLayer
        └── MSSQLDataLayer
"""

from .base import DatabaseDataLayer, DataLayer
from .factory import create_data_layer, register_backend

# Lazy imports — backend classes are only loaded when accessed, so
# missing optional dependencies (google-cloud-bigquery, oracledb,
# pyodbc) won't break imports of the core interface.


def __getattr__(name: str):
    """Lazily import backend classes on first access."""
    _lazy = {
        "FileDataLayer": (".file_backend", "FileDataLayer"),
        "BigQueryDataLayer": (".bigquery_backend", "BigQueryDataLayer"),
        "OracleDataLayer": (".oracle_backend", "OracleDataLayer"),
        "MSSQLDataLayer": (".mssql_backend", "MSSQLDataLayer"),
    }
    if name in _lazy:
        import importlib

        module_name, attr = _lazy[name]
        mod = importlib.import_module(module_name, package=__name__)
        return getattr(mod, attr)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "DataLayer",
    "DatabaseDataLayer",
    "FileDataLayer",
    "BigQueryDataLayer",
    "OracleDataLayer",
    "MSSQLDataLayer",
    "create_data_layer",
    "register_backend",
]
