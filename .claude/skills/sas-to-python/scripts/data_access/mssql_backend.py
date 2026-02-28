"""Microsoft SQL Server data access backend.

Replaces SAS ``LIBNAME lib ODBC`` / ``LIBNAME lib SQLSVR`` and
``PROC SQL CONNECT TO ODBC / SQLSVR``.

Requires:
    pip install pyodbc sqlalchemy
"""

from __future__ import annotations

import logging
from urllib.parse import quote_plus

import pandas as pd

from .base import DatabaseDataLayer

logger = logging.getLogger(__name__)

try:
    import pyodbc  # noqa: F401 — used by SQLAlchemy dialect
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import Engine
except ImportError:
    pyodbc = None  # type: ignore[assignment]
    create_engine = None  # type: ignore[assignment]


class MSSQLDataLayer(DatabaseDataLayer):
    """SQL Server backend for the data access layer.

    Supports both SQL Server authentication and Windows (trusted)
    authentication.

    Args:
        host: SQL Server hostname or IP.
        port: TCP port (default 1433).
        database: Database name.
        user: Login name (omit for Windows auth).
        password: Login password (omit for Windows auth).
        driver: ODBC driver name.
        schema: Default schema (default ``"dbo"``).
        engine: Pre-built SQLAlchemy engine (overrides other params).
    """

    def __init__(
        self,
        host: str | None = None,
        port: int = 1433,
        database: str | None = None,
        user: str | None = None,
        password: str | None = None,
        driver: str = "ODBC Driver 18 for SQL Server",
        schema: str = "dbo",
        engine: Engine | None = None,  # type: ignore[name-defined]
    ) -> None:
        if create_engine is None:
            raise ImportError(
                "pyodbc and sqlalchemy are required for MSSQLDataLayer. "
                "Install with: pip install pyodbc sqlalchemy"
            )

        if engine is not None:
            self._engine = engine
        else:
            if not all([host, database]):
                raise ValueError(
                    "Provide at least host and database — "
                    "or pass a pre-built SQLAlchemy engine."
                )
            if user and password:
                conn_str = (
                    f"DRIVER={{{driver}}};"
                    f"SERVER={host},{port};"
                    f"DATABASE={database};"
                    f"UID={user};PWD={password};"
                    "TrustServerCertificate=yes;"
                )
            else:
                conn_str = (
                    f"DRIVER={{{driver}}};"
                    f"SERVER={host},{port};"
                    f"DATABASE={database};"
                    "Trusted_Connection=yes;"
                    "TrustServerCertificate=yes;"
                )
            url = f"mssql+pyodbc:///?odbc_connect={quote_plus(conn_str)}"
            self._engine = create_engine(url)

        self.schema = schema
        logger.info("MSSQLDataLayer initialised (schema=%s)", schema)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_table(self, name: str) -> str:
        if "." in name:
            return name
        return f"{self.schema}.{name}" if self.schema else name

    # ------------------------------------------------------------------
    # DatabaseDataLayer interface — SQL
    # ------------------------------------------------------------------

    def query(
        self,
        sql: str,
        params: dict | None = None,
        max_rows: int | None = None,
    ) -> pd.DataFrame:
        logger.info("Executing query: %s...", sql[:100])
        with self._engine.connect() as conn:
            df = pd.read_sql(text(sql), conn, params=params)
        if max_rows:
            df = df.head(max_rows)
        logger.info("Query returned %d rows, %d columns", *df.shape)
        return df

    # ------------------------------------------------------------------
    # DataLayer interface — read / write / exists / list
    # ------------------------------------------------------------------

    def read_table(
        self,
        name: str,
        columns: list[str] | None = None,
        where: str | None = None,
        limit: int | None = None,
    ) -> pd.DataFrame:
        fq = self._resolve_table(name)
        col_str = ", ".join(columns) if columns else "*"
        if limit:
            sql = f"SELECT TOP {limit} {col_str} FROM {fq}"
        else:
            sql = f"SELECT {col_str} FROM {fq}"
        if where:
            sql += f" WHERE {where}"
        return self.query(sql)

    def write_table(
        self,
        df: pd.DataFrame,
        name: str,
        if_exists: str = "replace",
    ) -> None:
        fq = self._resolve_table(name)
        parts = fq.rsplit(".", 1)
        table_name = parts[-1]
        write_schema = parts[0] if len(parts) > 1 else self.schema

        logger.info("Writing %d rows to %s (%s)", len(df), fq, if_exists)
        df.to_sql(
            table_name,
            self._engine,
            schema=write_schema,
            if_exists=if_exists,
            index=False,
        )

    def table_exists(self, name: str) -> bool:
        fq = self._resolve_table(name)
        parts = fq.rsplit(".", 1)
        table_name = parts[-1]
        check_schema = parts[0] if len(parts) > 1 else self.schema

        sql = (
            "SELECT 1 FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_NAME = :tbl AND TABLE_SCHEMA = :schema"
        )
        df = self.query(sql, {"tbl": table_name, "schema": check_schema}, max_rows=1)
        return not df.empty

    def list_tables(self) -> list[str]:
        sql = (
            "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA = :schema AND TABLE_TYPE = 'BASE TABLE' "
            "ORDER BY TABLE_NAME"
        )
        df = self.query(sql, {"schema": self.schema})
        return df.iloc[:, 0].tolist()
