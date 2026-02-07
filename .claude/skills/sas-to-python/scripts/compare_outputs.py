#!/usr/bin/env python3
"""Compare SAS output (CSV/SAS7BDAT) against Python output DataFrame.

Usage:
    python compare_outputs.py sas_output.csv python_output.csv --key-cols id date --rtol 1e-10
    python compare_outputs.py sas_output.sas7bdat python_output.csv --sort-by id

Can also be imported and used programmatically:
    from compare_outputs import compare_dataframes, generate_report
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def load_file(path: str) -> pd.DataFrame:
    """Load CSV or SAS7BDAT file into DataFrame."""
    p = Path(path)
    if p.suffix == ".csv":
        return pd.read_csv(p)
    elif p.suffix == ".sas7bdat":
        return pd.read_sas(p, format="sas7bdat", encoding="latin-1")
    elif p.suffix in (".xlsx", ".xls"):
        return pd.read_excel(p)
    elif p.suffix == ".parquet":
        return pd.read_parquet(p)
    else:
        raise ValueError(f"Unsupported file format: {p.suffix}")


def compare_dataframes(
    sas_df: pd.DataFrame,
    python_df: pd.DataFrame,
    key_cols: list[str] | None = None,
    numeric_rtol: float = 1e-10,
    numeric_atol: float = 1e-12,
    sort_by: list[str] | None = None,
    strip_strings: bool = True,
) -> dict:
    """Compare two DataFrames and produce a detailed comparison report.

    Args:
        sas_df: Reference DataFrame (from SAS output).
        python_df: Test DataFrame (from Python conversion).
        key_cols: Columns to use for row alignment via merge.
        numeric_rtol: Relative tolerance for numeric comparison.
        numeric_atol: Absolute tolerance for numeric comparison.
        sort_by: Columns to sort both DataFrames before positional comparison.
        strip_strings: Whether to strip whitespace from string columns.

    Returns:
        Dict with match status and detailed diff information.
    """
    report = {
        "overall_match": True,
        "sas_shape": list(sas_df.shape),
        "python_shape": list(python_df.shape),
        "shape_match": sas_df.shape == python_df.shape,
        "column_analysis": {
            "sas_only": sorted(set(sas_df.columns) - set(python_df.columns)),
            "python_only": sorted(set(python_df.columns) - set(sas_df.columns)),
            "common": sorted(set(sas_df.columns) & set(python_df.columns)),
        },
        "column_diffs": [],
        "summary": {},
    }

    common_cols = report["column_analysis"]["common"]
    if not common_cols:
        report["overall_match"] = False
        report["summary"]["error"] = "No common columns found"
        return report

    # Align DataFrames
    sas_aligned = sas_df[common_cols].copy()
    py_aligned = python_df[common_cols].copy()

    if sort_by:
        sort_cols = [c for c in sort_by if c in common_cols]
        sas_aligned = sas_aligned.sort_values(sort_cols).reset_index(drop=True)
        py_aligned = py_aligned.sort_values(sort_cols).reset_index(drop=True)

    if key_cols:
        merged = pd.merge(
            sas_aligned, py_aligned,
            on=key_cols, how="outer", suffixes=("_sas", "_python"), indicator=True,
        )
        report["row_alignment"] = {
            "both": int((merged["_merge"] == "both").sum()),
            "sas_only": int((merged["_merge"] == "left_only").sum()),
            "python_only": int((merged["_merge"] == "right_only").sum()),
        }
        if report["row_alignment"]["sas_only"] > 0 or report["row_alignment"]["python_only"] > 0:
            report["overall_match"] = False

    # Row count check
    min_rows = min(len(sas_aligned), len(py_aligned))
    if len(sas_aligned) != len(py_aligned):
        report["overall_match"] = False
        report["summary"]["row_count_mismatch"] = {
            "sas": len(sas_aligned),
            "python": len(py_aligned),
        }
    sas_aligned = sas_aligned.iloc[:min_rows]
    py_aligned = py_aligned.iloc[:min_rows]

    # Strip strings
    if strip_strings:
        for col in common_cols:
            if sas_aligned[col].dtype == object:
                sas_aligned[col] = sas_aligned[col].astype(str).str.strip()
            if py_aligned[col].dtype == object:
                py_aligned[col] = py_aligned[col].astype(str).str.strip()

    # Column-by-column comparison
    total_mismatches = 0
    for col in common_cols:
        col_report = {"column": col, "dtype_sas": str(sas_aligned[col].dtype), "dtype_python": str(py_aligned[col].dtype)}

        sas_col = sas_aligned[col]
        py_col = py_aligned[col]

        if pd.api.types.is_numeric_dtype(sas_col) and pd.api.types.is_numeric_dtype(py_col):
            both_nan = sas_col.isna() & py_col.isna()
            one_nan = sas_col.isna() ^ py_col.isna()
            neither_nan = ~sas_col.isna() & ~py_col.isna()
            val_match = np.isclose(
                sas_col[neither_nan].values, py_col[neither_nan].values,
                rtol=numeric_rtol, atol=numeric_atol,
            )
            n_mismatch = int(one_nan.sum() + (~val_match).sum())
            if n_mismatch > 0 and neither_nan.any():
                diffs = np.abs(sas_col[neither_nan].values - py_col[neither_nan].values)
                col_report["max_abs_diff"] = float(np.nanmax(diffs))
                col_report["mean_abs_diff"] = float(np.nanmean(diffs))
        else:
            matches = sas_col.astype(str) == py_col.astype(str)
            n_mismatch = int((~matches).sum())

        col_report["n_mismatches"] = n_mismatch
        col_report["pct_match"] = round((1 - n_mismatch / max(min_rows, 1)) * 100, 4)
        total_mismatches += n_mismatch

        if n_mismatch > 0:
            report["overall_match"] = False
            mismatch_idx = sas_aligned.index[
                sas_col.astype(str) != py_col.astype(str)
            ][:5]
            col_report["sample_diffs"] = [
                {"row": int(i), "sas": str(sas_aligned.loc[i, col]), "python": str(py_aligned.loc[i, col])}
                for i in mismatch_idx
            ]
        report["column_diffs"].append(col_report)

    report["summary"] = {
        "total_cells_compared": min_rows * len(common_cols),
        "total_mismatches": total_mismatches,
        "overall_match_pct": round(
            (1 - total_mismatches / max(min_rows * len(common_cols), 1)) * 100, 4
        ),
    }
    return report


def generate_report(report: dict) -> str:
    """Generate human-readable text report from comparison dict."""
    lines = []
    lines.append("=" * 60)
    lines.append("SAS vs Python Output Comparison Report")
    lines.append("=" * 60)
    lines.append(f"Overall Match: {'✅ PASS' if report['overall_match'] else '❌ FAIL'}")
    lines.append(f"SAS shape: {report['sas_shape']}  |  Python shape: {report['python_shape']}")
    lines.append("")

    if report["column_analysis"]["sas_only"]:
        lines.append(f"⚠️  Columns only in SAS: {report['column_analysis']['sas_only']}")
    if report["column_analysis"]["python_only"]:
        lines.append(f"⚠️  Columns only in Python: {report['column_analysis']['python_only']}")
    lines.append("")

    summary = report.get("summary", {})
    lines.append(f"Cells compared: {summary.get('total_cells_compared', 'N/A')}")
    lines.append(f"Total mismatches: {summary.get('total_mismatches', 'N/A')}")
    lines.append(f"Match percentage: {summary.get('overall_match_pct', 'N/A')}%")
    lines.append("")

    mismatched_cols = [c for c in report["column_diffs"] if c["n_mismatches"] > 0]
    if mismatched_cols:
        lines.append("Columns with differences:")
        lines.append("-" * 40)
        for cd in mismatched_cols:
            lines.append(f"  {cd['column']}: {cd['n_mismatches']} mismatches ({cd['pct_match']}% match)")
            if "max_abs_diff" in cd:
                lines.append(f"    Max abs diff: {cd['max_abs_diff']:.2e}")
            for sd in cd.get("sample_diffs", []):
                lines.append(f"    Row {sd['row']}: SAS={sd['sas']}  Python={sd['python']}")
        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Compare SAS and Python output files")
    parser.add_argument("sas_file", help="Path to SAS output file (CSV/SAS7BDAT)")
    parser.add_argument("python_file", help="Path to Python output file (CSV)")
    parser.add_argument("--key-cols", nargs="+", help="Key columns for row alignment")
    parser.add_argument("--sort-by", nargs="+", help="Columns to sort before comparison")
    parser.add_argument("--rtol", type=float, default=1e-10, help="Relative tolerance")
    parser.add_argument("--atol", type=float, default=1e-12, help="Absolute tolerance")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    args = parser.parse_args()

    sas_df = load_file(args.sas_file)
    python_df = load_file(args.python_file)

    report = compare_dataframes(
        sas_df, python_df,
        key_cols=args.key_cols,
        sort_by=args.sort_by,
        numeric_rtol=args.rtol,
        numeric_atol=args.atol,
    )

    if args.json:
        print(json.dumps(report, indent=2, default=str))
    else:
        print(generate_report(report))

    sys.exit(0 if report["overall_match"] else 1)


if __name__ == "__main__":
    main()
