"""Oracle database data access backend.

Replaces SAS ``LIBNAME lib ORACLE`` and ``PROC SQL CONNECT TO ORACLE``.

Requires:
    pip install oracledb sqlalchemy
"""

from __future__ import annotations

import logging

import pandas as pd

from .base import DatabaseDataLayer

logger = logging.getLogger(__name__)

try:
    import oracledb  # noqa: F401 — used by SQLAlchemy dialect
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import Engine
except ImportError:
    oracledb = None  # type: ignore[assignment]
    create_engine = None  # type: ignore[assignment]


class OracleDataLayer(DatabaseDataLayer):
    """Oracle backend for the data access layer.

    Accepts either explicit connection parameters or a pre-built
    SQLAlchemy engine.

    Args:
        host: Oracle server hostname.
        port: Listener port (default 1521).
        service_name: Oracle service name.
        user: Database username.
        password: Database password.
        schema: Default schema to qualify unqualified table names.
        engine: Pre-built SQLAlchemy engine (overrides host/port/… params).
    """

    def __init__(
        self,
        host: str | None = None,
        port: int = 1521,
        service_name: str | None = None,
        user: str | None = None,
        password: str | None = None,
        schema: str | None = None,
        engine: Engine | None = None,  # type: ignore[name-defined]
    ) -> None:
        if create_engine is None:
            raise ImportError(
                "oracledb and sqlalchemy are required for OracleDataLayer. "
                "Install with: pip install oracledb sqlalchemy"
            )

        if engine is not None:
            self._engine = engine
        else:
            if not all([host, service_name, user, password]):
                raise ValueError(
                    "Provide host, service_name, user, and password — "
                    "or pass a pre-built SQLAlchemy engine."
                )
            dsn = f"(DESCRIPTION=(ADDRESS=(PROTOCOL=TCP)(HOST={host})(PORT={port}))(CONNECT_DATA=(SERVICE_NAME={service_name})))"
            url = f"oracle+oracledb://{user}:{password}@{dsn}"
            self._engine = create_engine(url)

        self.schema = schema
        logger.info("OracleDataLayer initialised (schema=%s)", schema)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_table(self, name: str) -> str:
        if "." in name:
            return name
        if self.schema:
            return f"{self.schema}.{name}"
        return name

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
        sql = f"SELECT {col_str} FROM {fq}"
        if where:
            sql += f" WHERE {where}"
        if limit:
            sql += f" FETCH FIRST {limit} ROWS ONLY"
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
        table_name = parts[-1].upper()
        check_schema = parts[0].upper() if len(parts) > 1 else None

        sql = "SELECT 1 FROM all_tables WHERE table_name = :tbl"
        params: dict = {"tbl": table_name}
        if check_schema:
            sql += " AND owner = :owner"
            params["owner"] = check_schema

        df = self.query(sql, params, max_rows=1)
        return not df.empty

    def list_tables(self) -> list[str]:
        if self.schema:
            sql = (
                "SELECT table_name FROM all_tables "
                "WHERE owner = :owner ORDER BY table_name"
            )
            df = self.query(sql, {"owner": self.schema.upper()})
        else:
            sql = "SELECT table_name FROM user_tables ORDER BY table_name"
            df = self.query(sql)
        return df.iloc[:, 0].tolist()
