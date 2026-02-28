"""File-based data access layer for CSV, JSON, and Parquet files.

Maps table names to files in a base directory:
    ``read_table("sales")`` → reads ``{base_path}/sales.parquet``
                               (or ``.csv`` / ``.json`` by priority)

Format auto-detection priority: Parquet > CSV > JSON.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .base import DataLayer

logger = logging.getLogger(__name__)

_SUPPORTED_EXTENSIONS = (".parquet", ".csv", ".json")
_FORMAT_PRIORITY = {".parquet": 0, ".csv": 1, ".json": 2}


class FileDataLayer(DataLayer):
    """Read/write DataFrames as files in a directory.

    Replaces SAS ``LIBNAME lib '/path/to/directory';`` for file-based
    libraries.

    Args:
        base_path: Directory where data files live.
        default_format: Format to use when *writing* new tables
            (``"csv"``, ``"json"``, or ``"parquet"``).  When *reading*,
            the format is auto-detected from existing files using the
            priority order Parquet > CSV > JSON.
    """

    def __init__(
        self,
        base_path: str | Path,
        default_format: str = "csv",
    ) -> None:
        self.base_path = Path(base_path)
        if not self.base_path.is_dir():
            raise FileNotFoundError(
                f"Base path does not exist or is not a directory: {self.base_path}"
            )
        if default_format not in ("csv", "json", "parquet"):
            raise ValueError(
                f"Unsupported default_format {default_format!r}. "
                "Choose from: csv, json, parquet"
            )
        self.default_format = default_format
        logger.info(
            "FileDataLayer initialised: base_path=%s, default_format=%s",
            self.base_path,
            self.default_format,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_file(self, name: str) -> Path | None:
        """Find the best matching file for *name* using priority order.

        Returns None when no supported file exists.
        """
        stem = Path(name).stem  # strip extension if caller included one
        candidates: list[tuple[int, Path]] = []
        for ext in _SUPPORTED_EXTENSIONS:
            path = self.base_path / f"{stem}{ext}"
            if path.is_file():
                candidates.append((_FORMAT_PRIORITY[ext], path))
        if not candidates:
            return None
        candidates.sort(key=lambda t: t[0])
        return candidates[0][1]

    @staticmethod
    def _read_file(path: Path) -> pd.DataFrame:
        """Read a single file into a DataFrame based on its extension."""
        ext = path.suffix.lower()
        if ext == ".csv":
            return pd.read_csv(path)
        elif ext == ".json":
            return pd.read_json(path)
        elif ext == ".parquet":
            return pd.read_parquet(path)
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    @staticmethod
    def _write_file(df: pd.DataFrame, path: Path) -> None:
        """Write a DataFrame to a file based on its extension."""
        ext = path.suffix.lower()
        if ext == ".csv":
            df.to_csv(path, index=False)
        elif ext == ".json":
            df.to_json(path, orient="records", indent=2)
        elif ext == ".parquet":
            df.to_parquet(path, index=False)
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    # ------------------------------------------------------------------
    # DataLayer interface
    # ------------------------------------------------------------------

    def read_table(
        self,
        name: str,
        columns: list[str] | None = None,
        where: str | None = None,
        limit: int | None = None,
    ) -> pd.DataFrame:
        path = self._resolve_file(name)
        if path is None:
            raise FileNotFoundError(
                f"No data file found for table {name!r} in {self.base_path}"
            )

        logger.info("Reading %s from %s", name, path)
        df = self._read_file(path)

        if columns:
            missing = set(columns) - set(df.columns)
            if missing:
                raise KeyError(f"Columns not found in {name}: {missing}")
            df = df[columns]

        if where:
            df = df.query(where)

        if limit:
            df = df.head(limit)

        logger.info("Read %d rows × %d columns from %s", *df.shape, name)
        return df

    def write_table(
        self,
        df: pd.DataFrame,
        name: str,
        if_exists: str = "replace",
    ) -> None:
        stem = Path(name).stem
        path = self.base_path / f"{stem}.{self.default_format}"

        if path.exists() and if_exists == "fail":
            raise FileExistsError(f"File already exists: {path}")

        if path.exists() and if_exists == "append":
            existing = self._read_file(path)
            df = pd.concat([existing, df], ignore_index=True)

        logger.info("Writing %d rows to %s", len(df), path)
        self._write_file(df, path)

    def table_exists(self, name: str) -> bool:
        return self._resolve_file(name) is not None

    def list_tables(self) -> list[str]:
        seen: dict[str, int] = {}
        for path in self.base_path.iterdir():
            if path.suffix.lower() in _SUPPORTED_EXTENSIONS:
                stem = path.stem
                prio = _FORMAT_PRIORITY.get(path.suffix.lower(), 99)
                if stem not in seen or prio < seen[stem]:
                    seen[stem] = prio
        return sorted(seen.keys())

    # ------------------------------------------------------------------
    # SQL methods — not supported for files
    # ------------------------------------------------------------------

    def query(self, sql: str, **kwargs):
        raise NotImplementedError(
            "SQL queries are not supported by FileDataLayer. "
            "Use read_table() with the 'where' parameter for basic filtering, "
            "or switch to a database backend for full SQL support."
        )
