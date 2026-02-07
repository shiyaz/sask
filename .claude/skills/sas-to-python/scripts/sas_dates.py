#!/usr/bin/env python3
"""Utilities for converting SAS date/datetime values and functions to Python.

SAS dates: integer days since 1960-01-01.
SAS datetimes: integer seconds since 1960-01-01 00:00:00.
SAS times: integer seconds since midnight.

Usage:
    from sas_dates import sas_date_to_python, python_to_sas_date, intnx, intck
"""

from datetime import datetime, timedelta
from typing import Optional, Union

import numpy as np
import pandas as pd

SAS_EPOCH = pd.Timestamp("1960-01-01")
SAS_EPOCH_DT = datetime(1960, 1, 1)


# --- Core conversions ---

def sas_date_to_python(sas_date: Union[int, float]) -> Optional[pd.Timestamp]:
    """Convert SAS numeric date (days since 1960-01-01) to pandas Timestamp."""
    if pd.isna(sas_date):
        return pd.NaT
    return SAS_EPOCH + pd.Timedelta(days=int(sas_date))


def python_to_sas_date(ts: Union[pd.Timestamp, datetime]) -> Optional[int]:
    """Convert Python datetime/Timestamp to SAS numeric date."""
    if pd.isna(ts):
        return None
    return (pd.Timestamp(ts) - SAS_EPOCH).days


def sas_datetime_to_python(sas_dt: Union[int, float]) -> Optional[pd.Timestamp]:
    """Convert SAS numeric datetime (seconds since 1960-01-01) to Timestamp."""
    if pd.isna(sas_dt):
        return pd.NaT
    return SAS_EPOCH + pd.Timedelta(seconds=float(sas_dt))


def python_to_sas_datetime(ts: Union[pd.Timestamp, datetime]) -> Optional[float]:
    """Convert Python datetime/Timestamp to SAS numeric datetime."""
    if pd.isna(ts):
        return None
    return (pd.Timestamp(ts) - SAS_EPOCH).total_seconds()


def sas_time_to_python(sas_time: Union[int, float]) -> Optional[pd.Timedelta]:
    """Convert SAS numeric time (seconds since midnight) to Timedelta."""
    if pd.isna(sas_time):
        return pd.NaT
    return pd.Timedelta(seconds=float(sas_time))


# --- Vectorized conversions for Series ---

def convert_sas_date_column(series: pd.Series) -> pd.Series:
    """Convert entire column of SAS numeric dates to Timestamps."""
    return pd.to_timedelta(series, unit="D") + SAS_EPOCH


def convert_sas_datetime_column(series: pd.Series) -> pd.Series:
    """Convert entire column of SAS numeric datetimes to Timestamps."""
    return pd.to_timedelta(series, unit="s") + SAS_EPOCH


# --- INTNX equivalent ---

_OFFSET_MAP = {
    "day": pd.offsets.Day,
    "week": pd.offsets.Week,
    "month": pd.offsets.MonthBegin,
    "year": pd.offsets.YearBegin,
    "qtr": pd.offsets.QuarterBegin,
    "quarter": pd.offsets.QuarterBegin,
}

_END_OFFSET_MAP = {
    "day": pd.offsets.Day,
    "week": pd.offsets.Week,
    "month": pd.offsets.MonthEnd,
    "year": pd.offsets.YearEnd,
    "qtr": pd.offsets.QuarterEnd,
    "quarter": pd.offsets.QuarterEnd,
}


def intnx(
    interval: str,
    start_date: Union[pd.Timestamp, datetime],
    increment: int,
    alignment: str = "beginning",
) -> pd.Timestamp:
    """Python equivalent of SAS INTNX function.

    Args:
        interval: 'day', 'week', 'month', 'qtr', 'year'.
        start_date: Starting date.
        increment: Number of intervals to advance (can be negative).
        alignment: 'beginning', 'middle', 'end', or 'same'.

    Returns:
        Adjusted date.

    Example:
        >>> intnx('month', pd.Timestamp('2024-01-15'), 3, 'beginning')
        Timestamp('2024-04-01')
    """
    ts = pd.Timestamp(start_date)
    interval_lower = interval.lower()

    if alignment == "same":
        offset_cls = _OFFSET_MAP.get(interval_lower)
        if offset_cls is None:
            raise ValueError(f"Unsupported interval: {interval}")
        if interval_lower == "month":
            new_month = ts.month + increment
            new_year = ts.year + (new_month - 1) // 12
            new_month = ((new_month - 1) % 12) + 1
            day = min(ts.day, pd.Timestamp(new_year, new_month, 1).days_in_month)
            return pd.Timestamp(new_year, new_month, day)
        return ts + offset_cls(increment)

    if alignment in ("beginning", "b"):
        offset_cls = _OFFSET_MAP.get(interval_lower)
        if offset_cls is None:
            raise ValueError(f"Unsupported interval: {interval}")
        if interval_lower == "month":
            base = ts.replace(day=1)
            return base + pd.offsets.MonthBegin(increment) if increment != 0 else base
        if interval_lower in ("year",):
            base = ts.replace(month=1, day=1)
            return base + pd.offsets.YearBegin(increment) if increment != 0 else base
        return ts + offset_cls(increment)

    if alignment in ("end", "e"):
        offset_cls = _END_OFFSET_MAP.get(interval_lower)
        if offset_cls is None:
            raise ValueError(f"Unsupported interval: {interval}")
        if interval_lower == "month":
            base = ts.replace(day=1)
            target = base + pd.offsets.MonthBegin(increment) if increment != 0 else base
            return target + pd.offsets.MonthEnd(0)
        if interval_lower in ("year",):
            base = ts.replace(month=1, day=1)
            target = base + pd.offsets.YearBegin(increment) if increment != 0 else base
            return target + pd.offsets.YearEnd(0)
        return ts + offset_cls(increment)

    if alignment in ("middle", "m"):
        begin = intnx(interval, start_date, increment, "beginning")
        end = intnx(interval, start_date, increment, "end")
        return begin + (end - begin) / 2

    raise ValueError(f"Unsupported alignment: {alignment}")


# --- INTCK equivalent ---

def intck(
    interval: str,
    start_date: Union[pd.Timestamp, datetime],
    end_date: Union[pd.Timestamp, datetime],
) -> int:
    """Python equivalent of SAS INTCK function.

    Counts the number of interval boundaries crossed between two dates.

    Args:
        interval: 'day', 'week', 'month', 'qtr', 'year'.
        start_date: Start date.
        end_date: End date.

    Returns:
        Number of intervals between dates.

    Example:
        >>> intck('month', pd.Timestamp('2024-01-15'), pd.Timestamp('2024-04-10'))
        3
    """
    s = pd.Timestamp(start_date)
    e = pd.Timestamp(end_date)
    interval_lower = interval.lower()

    if interval_lower == "day":
        return (e - s).days
    elif interval_lower == "week":
        return (e - s).days // 7
    elif interval_lower == "month":
        return (e.year - s.year) * 12 + (e.month - s.month)
    elif interval_lower in ("qtr", "quarter"):
        s_qtr = (s.year * 4) + (s.month - 1) // 3
        e_qtr = (e.year * 4) + (e.month - 1) // 3
        return e_qtr - s_qtr
    elif interval_lower == "year":
        return e.year - s.year
    else:
        raise ValueError(f"Unsupported interval: {interval}")
