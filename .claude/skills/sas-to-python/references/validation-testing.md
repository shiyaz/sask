# Validation & Testing Patterns

## Table of Contents
1. [Validation Strategy](#validation-strategy)
2. [Numeric Comparison Tolerances](#numeric-tolerance)
3. [DataFrame Comparison Utilities](#df-comparison)
4. [Unit Test Patterns](#unit-tests)
5. [Common Gotchas & Pitfalls](#gotchas)
6. [Output Documentation Template](#doc-template)

---

## 1. Validation Strategy {#validation-strategy}

Every SAS-to-Python conversion MUST include validation. The workflow:

1. **Run the original SAS code** and capture output datasets (CSV/SAS7BDAT exports)
2. **Run the Python conversion** on the same input data
3. **Compare outputs** row-by-row and column-by-column
4. **Document discrepancies** with root cause analysis

If SAS output isn't available, construct minimal reproducible test data that exercises each code path.

---

## 2. Numeric Comparison Tolerances {#numeric-tolerance}

SAS and Python use different floating-point implementations. Exact equality is rarely achievable.

```python
import numpy as np
import pandas as pd

def compare_numeric(
    sas_val: float,
    python_val: float,
    rtol: float = 1e-10,
    atol: float = 1e-12,
) -> bool:
    """Compare numeric values with tolerance, handling NaN/missing."""
    if pd.isna(sas_val) and pd.isna(python_val):
        return True
    if pd.isna(sas_val) or pd.isna(python_val):
        return False
    return np.isclose(sas_val, python_val, rtol=rtol, atol=atol)
```

**Recommended tolerances by context:**
- Financial/actuarial calculations: `rtol=1e-10, atol=1e-12`
- Statistical results (p-values, R²): `rtol=1e-6, atol=1e-8`
- Aggregated summaries: `rtol=1e-8, atol=1e-10`
- Integer counts: exact match expected

---

## 3. DataFrame Comparison Utilities {#df-comparison}

```python
def compare_dataframes(
    sas_df: pd.DataFrame,
    python_df: pd.DataFrame,
    key_cols: list[str] | None = None,
    numeric_rtol: float = 1e-10,
    sort_by: list[str] | None = None,
) -> dict:
    """Compare SAS output DataFrame against Python output.
    
    Returns dict with: match (bool), shape_match, column_match,
    row_diffs, value_diffs details.
    """
    report = {
        "match": True,
        "shape_match": sas_df.shape == python_df.shape,
        "sas_shape": sas_df.shape,
        "python_shape": python_df.shape,
        "column_match": set(sas_df.columns) == set(python_df.columns),
        "missing_in_python": set(sas_df.columns) - set(python_df.columns),
        "extra_in_python": set(python_df.columns) - set(sas_df.columns),
        "value_diffs": [],
    }
    
    if not report["shape_match"] or not report["column_match"]:
        report["match"] = False
        return report
    
    # Align column order
    python_df = python_df[sas_df.columns]
    
    # Sort if requested
    if sort_by:
        sas_df = sas_df.sort_values(sort_by).reset_index(drop=True)
        python_df = python_df.sort_values(sort_by).reset_index(drop=True)
    
    # Compare column by column
    common_cols = list(sas_df.columns)
    for col in common_cols:
        if pd.api.types.is_numeric_dtype(sas_df[col]):
            matches = np.isclose(
                sas_df[col].fillna(-999999),
                python_df[col].fillna(-999999),
                rtol=numeric_rtol,
                equal_nan=True,
            )
        else:
            sas_str = sas_df[col].astype(str).str.strip()
            py_str = python_df[col].astype(str).str.strip()
            matches = sas_str == py_str
        
        n_mismatches = (~matches).sum()
        if n_mismatches > 0:
            report["match"] = False
            mismatch_idx = sas_df.index[~matches][:5]  # first 5
            report["value_diffs"].append({
                "column": col,
                "n_mismatches": int(n_mismatches),
                "pct_mismatched": round(n_mismatches / len(sas_df) * 100, 4),
                "sample_diffs": [
                    {"row": int(i), "sas": sas_df.loc[i, col], "python": python_df.loc[i, col]}
                    for i in mismatch_idx
                ],
            })
    
    return report
```

---

## 4. Unit Test Patterns {#unit-tests}

Structure tests using pytest. Each converted SAS program should have a companion test file.

```python
# test_<module_name>.py
import pytest
import pandas as pd
import numpy as np
from <module_name> import <functions_under_test>


# -- Fixtures for test data --

@pytest.fixture
def sample_data():
    """Minimal dataset that exercises the conversion logic."""
    return pd.DataFrame({
        "id": [1, 1, 2, 2, 3],
        "date": pd.to_datetime(["2024-01-01", "2024-02-01", "2024-01-15", "2024-03-01", "2024-01-01"]),
        "amount": [100.0, 200.0, 150.0, 300.0, 50.0],
        "status": ["A", "A", "B", "A", "B"],
    })

@pytest.fixture
def sas_expected_output():
    """Expected output matching validated SAS results."""
    return pd.DataFrame({
        "id": [1, 2, 3],
        "total": [300.0, 450.0, 50.0],
        "n_records": [2, 2, 1],
    })


# -- Test categories --

class TestDataStepConversion:
    """Tests for DATA step logic conversions."""
    
    def test_basic_aggregation(self, sample_data, sas_expected_output):
        result = aggregate_by_id(sample_data)
        pd.testing.assert_frame_equal(
            result.sort_values("id").reset_index(drop=True),
            sas_expected_output.sort_values("id").reset_index(drop=True),
            check_dtype=False,
            rtol=1e-10,
        )
    
    def test_missing_values(self, sample_data):
        """Verify NaN handling matches SAS missing value behavior."""
        data_with_missing = sample_data.copy()
        data_with_missing.loc[0, "amount"] = np.nan
        result = aggregate_by_id(data_with_missing)
        # SAS SUM() ignores missing → Python should too
        assert result.loc[result["id"] == 1, "total"].iloc[0] == 200.0
    
    def test_empty_input(self):
        """Edge case: empty DataFrame."""
        empty = pd.DataFrame(columns=["id", "date", "amount", "status"])
        result = aggregate_by_id(empty)
        assert len(result) == 0
    
    def test_single_group(self):
        """Edge case: all rows in one group."""
        single = pd.DataFrame({
            "id": [1, 1, 1],
            "date": pd.to_datetime(["2024-01-01"] * 3),
            "amount": [10.0, 20.0, 30.0],
            "status": ["A", "A", "A"],
        })
        result = aggregate_by_id(single)
        assert len(result) == 1
        assert result["total"].iloc[0] == pytest.approx(60.0)


class TestRetainLogic:
    """Tests for RETAIN statement conversions."""
    
    def test_cumulative_sum_resets_per_group(self, sample_data):
        result = cumulative_by_group(sample_data, group="id", value="amount")
        group1 = result[result["id"] == 1]
        assert group1["cum_amount"].tolist() == [100.0, 300.0]
    
    def test_retain_with_conditions(self, sample_data):
        """Verify conditional retain logic preserves state correctly."""
        result = flag_status_change(sample_data)
        # Verify flag only triggers on status transitions
        assert result.loc[0, "flag"] == 0  # first in group


class TestNumericPrecision:
    """Validate floating-point consistency with SAS output."""
    
    @pytest.mark.parametrize("input_val,expected", [
        (0.1 + 0.2, 0.3),
        (1e-15, 1e-15),
        (1e15, 1e15),
    ])
    def test_floating_point_edge_cases(self, input_val, expected):
        assert input_val == pytest.approx(expected, rel=1e-10)
    
    def test_against_sas_reference(self, sas_reference_csv):
        """Compare full output against SAS-exported reference data."""
        python_result = run_full_pipeline(input_data)
        sas_result = pd.read_csv(sas_reference_csv)
        report = compare_dataframes(sas_result, python_result, sort_by=["id"])
        assert report["match"], f"Mismatches found: {report['value_diffs']}"
```

---

## 5. Common Gotchas & Pitfalls {#gotchas}

### Sort Order Matters
SAS BY-group processing requires sorted data and produces results in sort order. Always sort before comparing outputs.

### Missing Value Sort Order  
SAS sorts missing values FIRST. Pandas sorts NaN LAST. Use `na_position="first"`.

### Character Variable Padding
SAS pads character variables to their defined length with trailing spaces. Strip before comparing: `df["col"].str.strip()`.

### Numeric Precision in Aggregations
SAS uses extended precision internally. For large sums, differences can accumulate. Compare with appropriate tolerance.

### Date Epoch Difference
SAS epoch: 1960-01-01. Unix epoch: 1970-01-01. Difference: 3,653 days. When reading SAS7BDAT files, `pd.read_sas()` handles this automatically.

### PROC SQL vs pandas groupby
SAS PROC SQL `CALCULATED` keyword has no pandas equivalent. Recompute or use intermediate variables.

### SAS Automatic Type Conversion
SAS silently converts between char and numeric. Python raises TypeError. Always check types.

### WHERE vs IF in DATA Step
SAS `WHERE` filters before reading; `IF` filters after. In pandas, both become filtering, but be aware of the processing order difference when the original SAS code relies on this distinction.

---

## 6. Output Documentation Template {#doc-template}

Every converted module should include a docstring header:

```python
"""
Converted from: <original_sas_filename.sas>
Conversion date: YYYY-MM-DD
Original author: <SAS author if known>
Converted by: <converter name>

Purpose:
    <Brief description of what the SAS program does>

SAS constructs used:
    - DATA step with RETAIN and BY-group (FIRST./LAST.)
    - PROC SQL with subqueries
    - %macro with parameterized loops

Conversion notes:
    - RETAIN logic converted to groupby().apply() due to complex state
    - PROC SQL CONNECT TO removed; using SQLAlchemy engine instead
    - Date handling: SAS numeric dates converted via sas_date_to_python()

Validation status: VALIDATED | PENDING | PARTIAL
    - Compared against SAS output: <reference_file.csv>
    - Max numeric difference: <value>
    - Rows matched: <n>/<total>

Dependencies:
    - pandas >= 2.0
    - numpy
    - sqlalchemy (if database connectivity)
"""
```
