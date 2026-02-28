---
name: sas-to-python
description: >
  Convert SAS programs to idiomatic Python using pandas, numpy, and standard data science libraries.
  Handles all major SAS constructs: DATA steps (RETAIN, FIRST./LAST., BY-group, OUTPUT, arrays, DO loops),
  PROC SQL, PROC SORT, PROC MEANS/SUMMARY, PROC FREQ, PROC TRANSPOSE, PROC FORMAT, PROC REG/GLM/LOGISTIC,
  and the SAS macro facility (%macro, %let, %do, %if, macro variables, nested macros, dynamic code generation).
  
  Triggers: Any request involving SAS code, .sas files, SAS7BDAT data, or migration/conversion from SAS
  to Python. Also triggers for: comparing SAS and Python outputs, validating SAS-to-Python conversions,
  understanding SAS constructs and their Python equivalents, reading/processing SAS data files,
  or any mention of "SAS", "PROC", "DATA step", "macro variable", or "SAS7BDAT".
  
  Do NOT use for: general Python coding unrelated to SAS, R-to-Python conversions, or SPSS/Stata conversions.
---

# SAS to Python Conversion

## Conversion Workflow

1. **Analyze** the SAS code structure (identify DATA steps, PROCs, macros, dependencies)
2. **Identify** the conversion category for each block → read the appropriate reference
3. **Convert** using idiomatic Python patterns (not line-by-line translation)
4. **Add** comprehensive docstring with conversion metadata
5. **Write** unit tests validating against SAS output
6. **Validate** using `scripts/compare_outputs.py` if SAS reference data available

## Reference Files

Read these based on what the SAS code contains:

- **DATA step logic** (RETAIN, FIRST./LAST., arrays, SET/MERGE, OUTPUT, loops): See [references/data-step-patterns.md](references/data-step-patterns.md)
- **PROC statements** (SQL, SORT, MEANS, FREQ, TRANSPOSE, FORMAT, statistical): See [references/proc-patterns.md](references/proc-patterns.md)
- **Macro facility** (%macro, %let, %do, macro vars, nested macros): See [references/macro-patterns.md](references/macro-patterns.md)
- **Validation & testing** (comparison utilities, test patterns, gotchas): See [references/validation-testing.md](references/validation-testing.md)
- **Infrastructure** (execution environment, BigQuery connectivity, Streamlit GUI, project structure): See [references/infrastructure.md](references/infrastructure.md)

## Bundled Scripts

- `scripts/data_access/` — Pluggable data access layer supporting files (CSV, JSON, Parquet) and databases (BigQuery, Oracle, MSSQL). Provides a unified `DataLayer` interface so converted programs work against any backend without code changes. Use `from data_access import create_data_layer` with a config dict, or instantiate backends directly: `FileDataLayer`, `BigQueryDataLayer`, `OracleDataLayer`, `MSSQLDataLayer`. See [references/infrastructure.md §3](references/infrastructure.md) for full docs.
- `scripts/compare_outputs.py` — Compare SAS vs Python output DataFrames. Run standalone: `python compare_outputs.py sas.csv python.csv --sort-by id --rtol 1e-10`. Import: `from compare_outputs import compare_dataframes`.
- `scripts/sas_dates.py` — SAS date/datetime conversion utilities including INTNX and INTCK equivalents. Import: `from sas_dates import sas_date_to_python, intnx, intck`.

## Critical Conversion Principles

### Do NOT translate line-by-line
SAS and Python have fundamentally different paradigms. SAS is row-oriented (DATA step processes one row at a time); pandas is column-oriented (vectorized operations on entire arrays). A line-by-line translation produces slow, unmaintainable code.

**Bad:** Looping row-by-row with `iterrows()` for every operation.
**Good:** Using vectorized pandas operations, `groupby`, `merge`, `np.where`, `pd.cut`.

Reserve `iterrows()` / `groupby().apply()` ONLY for complex stateful RETAIN logic that genuinely requires row-by-row state tracking.

### Missing value semantics differ
- SAS `.` sorts as smallest value; pandas `NaN` sorts last → use `na_position="first"`
- SAS `SUM()` function ignores missing; Python `+` propagates NaN → use `np.nansum()` or `.sum()`
- SAS silent char↔numeric coercion; Python raises TypeError → always check types

### Date systems differ
SAS dates = days since 1960-01-01. Use `scripts/sas_dates.py` for all date conversions. When reading SAS7BDAT files, `pd.read_sas()` handles epoch conversion automatically.

### Statistical defaults differ
- PROC GLM: Type III SS. Python statsmodels: Type I. Always specify `typ=3`.
- PROC REG: listwise deletion by default. Ensure `df.dropna()` before fitting.
- PROC FASTCLUS strict=1: no sklearn equivalent. Manually filter outliers.

### Macro → Function mapping
SAS macros are text generators. Python functions are value transformers. Do not try to replicate macro text substitution. Instead, convert to parameterized functions that accept DataFrames and return DataFrames.

## Output Requirements

Every converted module MUST include:

1. **Module docstring** with: original filename, conversion date, SAS constructs used, conversion notes, validation status, dependencies
2. **Type hints** on all function signatures
3. **Unit tests** in a companion `test_*.py` file covering: happy path, missing value handling, empty input, single-group edge case, numeric precision validation against SAS reference
4. **Logging** via `logging` module (replaces `%put` statements)

## Conversion Decision Tree

```
SAS Block Type           → Action
─────────────────────────────────────
DATA step (simple)       → pandas vectorized operations
DATA step + RETAIN       → groupby().cumsum/shift/apply (see decision guide in data-step-patterns.md §2)
DATA step + FIRST./LAST. → groupby().first/last/transform('count')
DATA step + arrays       → numpy vectorized / column iteration
DATA step + DO loops     → list comprehension / for loop
PROC SQL                 → pandas chain or keep SQL with sqlalchemy
PROC SORT                → sort_values + drop_duplicates
PROC MEANS/SUMMARY       → groupby().agg()
PROC FREQ                → value_counts / crosstab + scipy chi2
PROC TRANSPOSE           → pivot_table / melt
PROC FORMAT              → pd.cut / dict.map
PROC REG/GLM/LOGISTIC    → statsmodels (match SAS defaults!)
%macro + %mend           → def function(): with DataFrame I/O
%let                     → variable assignment
%do loop                 → for loop (often replaced by single groupby)
%if/%then                → if/elif/else
LIBNAME                  → DataLayer (file/BigQuery/Oracle/MSSQL — see infrastructure.md §3)
PROC SQL CONNECT TO      → DatabaseDataLayer.query() with parameterized SQL
SAS EG / SAS Studio      → Streamlit app (see infrastructure.md)
```
