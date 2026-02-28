"""Google BigQuery data access backend.

Replaces SAS ``LIBNAME lib BIGQUERY`` and ``PROC SQL CONNECT TO BIGQUERY``.

Requires:
    pip install google-cloud-bigquery pandas-gbq db-dtypes pyarrow
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from .base import DatabaseDataLayer

logger = logging.getLogger(__name__)

try:
    from google.cloud import bigquery
except ImportError:
    bigquery = None  # type: ignore[assignment]


def _infer_bq_type(value: Any) -> str:
    """Infer BigQuery parameter type from a Python value."""
    if isinstance(value, bool):
        return "BOOL"
    if isinstance(value, int):
        return "INT64"
    if isinstance(value, float):
        return "FLOAT64"
    return "STRING"


class BigQueryDataLayer(DatabaseDataLayer):
    """BigQuery backend for the data access layer.

    Args:
        project: GCP project ID.
        default_dataset: Optional default dataset (schema) name.
        credentials: Optional google-auth credentials object.
        location: BigQuery location (e.g. ``"EU"``, ``"US"``).
    """

    def __init__(
        self,
        project: str,
        default_dataset: str | None = None,
        credentials: object | None = None,
        location: str = "EU",
    ) -> None:
        if bigquery is None:
            raise ImportError(
                "google-cloud-bigquery is required for BigQueryDataLayer. "
                "Install with: pip install google-cloud-bigquery pandas-gbq db-dtypes pyarrow"
            )
        self.project = project
        self.default_dataset = default_dataset
        self.location = location
        self.client = bigquery.Client(
            project=project,
            credentials=credentials,
            location=location,
        )
        logger.info("BigQueryDataLayer initialised for project=%s", project)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_table(self, table_ref: str) -> str:
        """Expand a short table name to a fully-qualified reference."""
        parts = table_ref.split(".")
        if len(parts) == 1 and self.default_dataset:
            return f"{self.project}.{self.default_dataset}.{table_ref}"
        if len(parts) == 2:
            return f"{self.project}.{table_ref}"
        return table_ref

    # ------------------------------------------------------------------
    # DatabaseDataLayer interface — SQL
    # ------------------------------------------------------------------

    def query(
        self,
        sql: str,
        params: dict | None = None,
        max_rows: int | None = None,
    ) -> pd.DataFrame:
        job_config = bigquery.QueryJobConfig()

        if params:
            job_config.query_parameters = [
                bigquery.ScalarQueryParameter(k, _infer_bq_type(v), v)
                for k, v in params.items()
            ]

        if self.default_dataset:
            job_config.default_dataset = f"{self.project}.{self.default_dataset}"

        logger.info("Executing query: %s...", sql[:100])
        result = self.client.query(sql, job_config=job_config).to_dataframe()

        if max_rows:
            result = result.head(max_rows)

        logger.info("Query returned %d rows, %d columns", *result.shape)
        return result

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
        sql = f"SELECT {col_str} FROM `{fq}`"
        if where:
            sql += f" WHERE {where}"
        if limit:
            sql += f" LIMIT {limit}"
        return self.query(sql)

    def write_table(
        self,
        df: pd.DataFrame,
        name: str,
        if_exists: str = "replace",
    ) -> None:
        fq = self._resolve_table(name)
        disposition_map = {
            "replace": bigquery.WriteDisposition.WRITE_TRUNCATE,
            "append": bigquery.WriteDisposition.WRITE_APPEND,
            "fail": bigquery.WriteDisposition.WRITE_EMPTY,
        }
        job_config = bigquery.LoadJobConfig(
            write_disposition=disposition_map[if_exists],
        )
        logger.info("Writing %d rows to %s (%s)", len(df), fq, if_exists)
        job = self.client.load_table_from_dataframe(df, fq, job_config=job_config)
        job.result()
        logger.info("Write complete: %s", fq)

    def table_exists(self, name: str) -> bool:
        try:
            self.client.get_table(self._resolve_table(name))
            return True
        except Exception:
            return False

    def list_tables(self) -> list[str]:
        dataset_ref = self.default_dataset or ""
        if not dataset_ref:
            logger.warning("list_tables requires a default_dataset; returning empty")
            return []
        tables = self.client.list_tables(f"{self.project}.{dataset_ref}")
        return sorted(t.table_id for t in tables)
