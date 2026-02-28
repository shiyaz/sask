"""Abstract base classes for the data access layer.

Provides a unified interface for reading/writing DataFrames across
file-based and database-backed data sources — the Python equivalent
of SAS LIBNAME, which abstracts where data lives so programs just
reference dataset names.

Hierarchy:
    DataLayer (ABC)         — universal read/write/exists/list
    └── DatabaseDataLayer   — adds SQL query/get_scalar/get_list
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

import pandas as pd

logger = logging.getLogger(__name__)


class DataLayer(ABC):
    """Abstract base for all data backends.

    Every backend must support at minimum:
    - read_table / write_table  (DataFrame ↔ named dataset)
    - table_exists / list_tables (discovery)

    Replaces SAS LIBNAME for both file and database engines.
    """

    # ------------------------------------------------------------------
    # Core I/O — every backend must implement these
    # ------------------------------------------------------------------

    @abstractmethod
    def read_table(
        self,
        name: str,
        columns: list[str] | None = None,
        where: str | None = None,
        limit: int | None = None,
    ) -> pd.DataFrame:
        """Read a named dataset into a DataFrame.

        Args:
            name: Dataset/table name.  For files this is the stem
                  (e.g. ``"sales"`` → ``sales.csv``).  For databases
                  this may be ``"schema.table"`` or just ``"table"``.
            columns: Optional subset of columns to return.
            where: Optional filter expression.  Databases accept SQL
                   WHERE syntax; file backends apply pandas query().
            limit: Maximum number of rows to return.

        Returns:
            pandas DataFrame with the requested data.
        """

    @abstractmethod
    def write_table(
        self,
        df: pd.DataFrame,
        name: str,
        if_exists: str = "replace",
    ) -> None:
        """Write a DataFrame to a named dataset.

        Args:
            df: Data to write.
            name: Destination dataset name.
            if_exists: ``"replace"`` (default), ``"append"``, or ``"fail"``.
        """

    @abstractmethod
    def table_exists(self, name: str) -> bool:
        """Return True if the named dataset exists."""

    @abstractmethod
    def list_tables(self) -> list[str]:
        """Return names of all available datasets."""


class DatabaseDataLayer(DataLayer):
    """Extended base for SQL-capable backends (BigQuery, Oracle, MSSQL).

    Adds ``query()``, ``get_scalar()``, and ``get_list()`` on top of the
    universal DataLayer interface.  ``get_scalar`` and ``get_list`` have
    default implementations that delegate to ``query()``.
    """

    @abstractmethod
    def query(
        self,
        sql: str,
        params: dict | None = None,
        max_rows: int | None = None,
    ) -> pd.DataFrame:
        """Execute arbitrary SQL and return results as a DataFrame.

        Args:
            sql: SQL query string.  Parameter placeholders depend on
                 the backend (e.g. ``@param`` for BigQuery, ``:param``
                 for Oracle/MSSQL).
            params: Bind parameters.
            max_rows: Optional row cap applied *after* execution.

        Returns:
            Query results as a pandas DataFrame.
        """

    def get_scalar(self, sql: str, params: dict | None = None):
        """Execute a query and return the single top-left value.

        Replaces SAS ``SELECT value INTO :macro_var FROM …``.
        """
        df = self.query(sql, params, max_rows=1)
        if df.empty:
            return None
        return df.iloc[0, 0]

    def get_list(self, sql: str, params: dict | None = None) -> list:
        """Execute a query and return the first column as a list.

        Replaces SAS ``SELECT col INTO :v1-:vN FROM …`` or
        ``SELECT col INTO :list SEPARATED BY ',' FROM …``.
        """
        df = self.query(sql, params)
        if df.empty:
            return []
        return df.iloc[:, 0].tolist()
