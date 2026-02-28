# SAS to Python Conversion Skill

A comprehensive Claude Code skill for converting SAS programs to idiomatic Python using pandas, numpy, and standard data science libraries.

## Overview

This skill provides expert guidance for converting SAS statistical programs to modern Python code. It handles all major SAS constructs including DATA steps, PROC statements, and the SAS macro facility, with emphasis on idiomatic Python patterns rather than literal line-by-line translation.

## Project Structure

```
.claude/skills/sas-to-python/
├── SKILL.md                        # Main skill definition and workflow
├── references/                     # Conversion pattern guides
│   ├── data-step-patterns.md      # DATA step conversions (RETAIN, FIRST./LAST., arrays, etc.)
│   ├── proc-patterns.md           # PROC statement conversions (SQL, SORT, MEANS, etc.)
│   ├── macro-patterns.md          # SAS macro facility conversions
│   ├── infrastructure.md          # Data access, BigQuery, Streamlit, project structure
│   └── validation-testing.md      # Testing strategies and validation utilities
└── scripts/                        # Utility scripts
    ├── data_access/               # Pluggable data access layer
    │   ├── __init__.py            # Exports: DataLayer, create_data_layer, backends
    │   ├── base.py                # DataLayer ABC + DatabaseDataLayer
    │   ├── file_backend.py        # CSV / JSON / Parquet
    │   ├── bigquery_backend.py    # Google BigQuery
    │   ├── oracle_backend.py      # Oracle via oracledb + SQLAlchemy
    │   ├── mssql_backend.py       # SQL Server via pyodbc + SQLAlchemy
    │   └── factory.py             # create_data_layer(config) factory
    ├── sas_dates.py               # SAS date conversion utilities (INTNX, INTCK)
    └── compare_outputs.py         # Output validation and comparison tool
```

## Skill Capabilities

### Supported SAS Constructs

**DATA Steps:**
- Basic operations and filtering
- RETAIN statements (stateful logic)
- FIRST. and LAST. BY-group processing
- Arrays and DO loops
- SET/MERGE operations
- OUTPUT statements
- Missing value handling

**PROC Statements:**
- PROC SQL (queries, joins, aggregations)
- PROC SORT (sorting, deduplication)
- PROC MEANS/SUMMARY (descriptive statistics)
- PROC FREQ (frequency tables, chi-square tests)
- PROC TRANSPOSE (wide/long transformations)
- PROC FORMAT (value mapping)
- PROC IMPORT/EXPORT (data I/O)
- PROC REG/GLM/LOGISTIC (statistical modeling)
- PROC FASTCLUS (clustering)

**Macro Facility:**
- %let (macro variables)
- %macro/%mend (parameterized code blocks)
- %do loops (iteration)
- %if/%then/%else (conditional logic)
- Nested macros
- Dynamic code generation
- System macro variables

### Conversion Philosophy

**Key Principle:** This skill promotes **idiomatic Python** over literal translation.

- ❌ **Don't:** Translate SAS code line-by-line with row iteration
- ✅ **Do:** Use vectorized pandas operations and functional patterns

SAS processes data row-by-row (DATA step). Python/pandas operates on entire columns (vectorized). The skill guides you to leverage pandas' strengths for cleaner, faster code.

## Usage

### Triggering the Skill

This skill automatically activates when you:
- Mention SAS code, .sas files, or SAS7BDAT data
- Request SAS-to-Python conversion or migration
- Compare SAS and Python outputs
- Ask about SAS constructs like PROC, DATA step, or macro variables
- Work with SAS data formats

### Conversion Workflow

The skill follows this systematic approach:

1. **Analyze** - Parse SAS code structure (identify DATA steps, PROCs, macros, dependencies)
2. **Identify** - Categorize each block and reference appropriate pattern guides
3. **Convert** - Apply idiomatic Python patterns (not literal translation)
4. **Document** - Add comprehensive docstrings with conversion metadata
5. **Test** - Write unit tests validating against SAS output
6. **Validate** - Use `compare_outputs.py` to verify numerical accuracy

### Example Conversion

**SAS Code:**
```sas
proc sort data=sales; by region; run;
data cum_sales;
    set sales;
    by region;
    retain cum_amount;
    if first.region then cum_amount = amount;
    else cum_amount = cum_amount + amount;
run;
```

**Idiomatic Python:**
```python
sales = sales.sort_values("region")
sales["cum_amount"] = sales.groupby("region")["amount"].cumsum()
```

Notice how the Python version:
- Combines sort and transformation
- Uses vectorized `cumsum()` instead of row-by-row RETAIN
- Eliminates explicit state management

## Reference Guides

### 1. DATA Step Patterns ([data-step-patterns.md](/.claude/skills/sas-to-python/references/data-step-patterns.md))

Covers:
- Basic operations → DataFrame transformations
- RETAIN logic → groupby/cumsum/apply
- FIRST./LAST. → groupby aggregations
- Arrays → vectorized numpy operations
- OUTPUT statements → DataFrame construction
- SET/MERGE → concat/merge
- Conditional logic → np.where/np.select
- DO loops → list comprehensions
- Missing value semantics (SAS `.` vs pandas `NaN`)
- Date processing (SAS epoch vs Unix epoch)

### 2. PROC Patterns ([proc-patterns.md](/.claude/skills/sas-to-python/references/proc-patterns.md))

Covers:
- PROC SQL → pandas chains or sqlalchemy
- PROC SORT → sort_values + drop_duplicates
- PROC MEANS → groupby().agg()
- PROC FREQ → value_counts + crosstab
- PROC TRANSPOSE → pivot_table/melt
- PROC FORMAT → pd.cut/map
- Statistical PROCs → statsmodels (with SAS-compatible defaults)

### 3. Macro Patterns ([macro-patterns.md](/.claude/skills/sas-to-python/references/macro-patterns.md))

Covers:
- %let → Python variables
- %macro/%mend → def functions
- %do loops → for loops or groupby
- %if/%then → if/else
- Nested macros → composed functions
- Dynamic code generation → string templates/functions
- System variables → Python equivalents

### 4. Validation & Testing ([validation-testing.md](/.claude/skills/sas-to-python/references/validation-testing.md))

Covers:
- Validation strategy and workflow
- Numeric comparison tolerances
- DataFrame comparison utilities
- Unit test patterns with pytest
- Common gotchas (sort order, missing values, date epochs)
- Documentation templates

## Bundled Utilities

### data_access (package)

Pluggable data access layer that abstracts where data lives — the Python equivalent of SAS `LIBNAME`. Supports file-based sources (CSV, JSON, Parquet) and databases (BigQuery, Oracle, MSSQL) behind a unified interface.

**Quick Start:**
```python
from data_access import create_data_layer

# Configure once — from YAML, env vars, or dict
dl = create_data_layer({"type": "file", "base_path": "/data"})
# OR: {"type": "bigquery", "project": "my-proj", "default_dataset": "ds"}
# OR: {"type": "oracle", "host": "...", "service_name": "...", "user": "...", "password": "..."}
# OR: {"type": "mssql", "host": "...", "database": "...", "user": "...", "password": "..."}

# Use the same interface everywhere
df = dl.read_table("sales")
dl.write_table(output, "summary")
print(dl.list_tables())
```

**Class Hierarchy:**
```
DataLayer (ABC)               — read_table / write_table / table_exists / list_tables
├── FileDataLayer             — CSV, JSON, Parquet (auto-detect priority: Parquet > CSV > JSON)
└── DatabaseDataLayer (ABC)   — adds query / get_scalar / get_list
    ├── BigQueryDataLayer     — Google BigQuery
    ├── OracleDataLayer       — Oracle via oracledb + SQLAlchemy
    └── MSSQLDataLayer        — SQL Server via pyodbc + SQLAlchemy
```

**Features:**
- Backend-agnostic code: converted SAS programs accept `DataLayer` and work unchanged across all backends
- Factory pattern: `create_data_layer(config)` instantiates the right backend from a config dict
- Extensible: `register_backend("snowflake", "module", "Class")` to add custom backends
- Lazy imports: missing optional dependencies (e.g. `oracledb`) only error when that backend is actually used
- Full details: see [references/infrastructure.md §3](/.claude/skills/sas-to-python/references/infrastructure.md)

### sas_dates.py

Utilities for converting SAS date/datetime values and functions to Python.

**Key Functions:**
```python
from sas_dates import sas_date_to_python, intnx, intck

# Convert SAS numeric date (days since 1960-01-01)
py_date = sas_date_to_python(21915)  # → Timestamp('2020-01-01')

# SAS INTNX equivalent (advance by intervals)
next_month = intnx('month', pd.Timestamp('2024-01-15'), 3, 'beginning')
# → Timestamp('2024-04-01')

# SAS INTCK equivalent (count interval boundaries)
months_between = intck('month', start_date, end_date)
```

**Features:**
- Date/datetime/time conversions
- Vectorized column conversions
- INTNX (interval advancement)
- INTCK (interval counting)
- Handles SAS epoch (1960-01-01) vs Unix epoch

### compare_outputs.py

Compare SAS output against Python output with detailed diff reporting.

**Command Line Usage:**
```bash
# Compare CSV outputs
python compare_outputs.py sas_output.csv python_output.csv --sort-by id --rtol 1e-10

# Compare SAS7BDAT against Python CSV
python compare_outputs.py data.sas7bdat python_output.csv --key-cols patient_id date

# Generate JSON report
python compare_outputs.py sas.csv python.csv --json > report.json
```

**Programmatic Usage:**
```python
from compare_outputs import compare_dataframes, generate_report

report = compare_dataframes(
    sas_df, python_df,
    sort_by=["id"],
    numeric_rtol=1e-10
)

if not report["overall_match"]:
    print(generate_report(report))
```

**Features:**
- Multi-format support (CSV, SAS7BDAT, Excel, Parquet)
- Row alignment via key columns or sorting
- Configurable numeric tolerances
- String whitespace stripping (matches SAS character padding)
- Detailed mismatch reporting with sample diffs
- JSON or human-readable output

## Critical Conversion Principles

### 1. Avoid Line-by-Line Translation

**Bad (literal translation):**
```python
for idx, row in df.iterrows():
    if row['age'] > 30:
        df.at[idx, 'category'] = 'Senior'
```

**Good (vectorized):**
```python
df.loc[df['age'] > 30, 'category'] = 'Senior'
```

### 2. Missing Value Semantics Differ

| Behavior | SAS | Python/pandas |
|----------|-----|---------------|
| Arithmetic | `3 + . = .` | `3 + np.nan = nan` ✓ (same) |
| SUM function | `sum(3, .) = 3` | Use `np.nansum()` or `.sum()` |
| Sort order | `.` sorts first | `NaN` sorts last (use `na_position="first"`) |
| Comparison | `.` treated as -∞ | `NaN` comparisons return False |

### 3. Date Systems Differ

- **SAS dates:** Days since 1960-01-01
- **Python dates:** Days since 1970-01-01 (Unix epoch)
- **Solution:** Use `sas_dates.py` utilities or rely on `pd.read_sas()` auto-conversion

### 4. Statistical Defaults Differ

| Procedure | SAS Default | Python Default | Fix |
|-----------|-------------|----------------|-----|
| PROC GLM | Type III SS | Type I SS | Specify `typ=3` |
| PROC REG | Listwise deletion | Keep NaNs | Call `df.dropna()` first |

### 5. Macros ≠ Functions

SAS macros generate text at compile time. Python functions transform values at runtime.

**Don't try to replicate macro text substitution.** Instead, convert to parameterized functions that accept and return DataFrames.

## Output Requirements

Every converted module must include:

1. **Module docstring** with:
   - Original SAS filename
   - Conversion date
   - SAS constructs used
   - Conversion notes
   - Validation status
   - Dependencies

2. **Type hints** on all function signatures

3. **Unit tests** in companion `test_*.py` file covering:
   - Happy path
   - Missing value handling
   - Empty input edge case
   - Single-group edge case
   - Numeric precision validation

4. **Logging** via `logging` module (replaces `%put` statements)

## Validation Workflow

For production conversions:

```bash
# 1. Run original SAS code and export output
# (in SAS environment)
proc export data=work.final_output
    outfile='sas_output.csv'
    dbms=csv replace;
run;

# 2. Run Python conversion on same input
python my_conversion.py input.sas7bdat -o python_output.csv

# 3. Compare outputs
python scripts/compare_outputs.py sas_output.csv python_output.csv \
    --sort-by id date \
    --rtol 1e-10

# 4. Run unit tests
pytest test_my_conversion.py -v
```

## Common Gotchas

1. **Sort order matters** - SAS BY-group processing requires sorted data
2. **Missing value sort order** - Use `na_position="first"` to match SAS
3. **Character padding** - SAS pads with trailing spaces; use `.str.strip()`
4. **Numeric precision** - Use appropriate tolerances (1e-10 typical)
5. **Date epochs** - Remember 1960 vs 1970 difference
6. **PROC SQL CALCULATED** - No pandas equivalent; use intermediate variables
7. **WHERE vs IF** - In SAS these differ in timing; both become filters in pandas

## Dependencies

Python packages required for conversions:

```bash
pip install pandas numpy scipy statsmodels scikit-learn sqlalchemy
```

Optional for reading SAS files:
```bash
pip install pyreadstat  # For faster SAS7BDAT reading
```

## Examples

See reference markdown files for extensive examples:
- [DATA step examples](/.claude/skills/sas-to-python/references/data-step-patterns.md)
- [PROC examples](/.claude/skills/sas-to-python/references/proc-patterns.md)
- [Macro examples](/.claude/skills/sas-to-python/references/macro-patterns.md)

## Decision Tree

Quick reference for conversion approach:

```
SAS Construct              → Python Approach
─────────────────────────────────────────────────
DATA step (simple)         → pandas vectorized operations
DATA step + RETAIN         → groupby().cumsum/shift/apply
DATA step + FIRST./LAST.   → groupby().first/last/transform
DATA step + arrays         → numpy vectorized operations
DATA step + DO loops       → list comprehension / for loop
PROC SQL                   → pandas chain or sqlalchemy
PROC SORT                  → sort_values + drop_duplicates
PROC MEANS                 → groupby().agg()
PROC FREQ                  → value_counts / crosstab
PROC TRANSPOSE             → pivot_table / melt
PROC FORMAT                → pd.cut / map
PROC REG/GLM               → statsmodels (match defaults!)
%macro + %mend             → def function()
%let                       → variable assignment
%do loop                   → for loop or single groupby
%if/%then                  → if/elif/else
LIBNAME                    → DataLayer (file/BigQuery/Oracle/MSSQL)
PROC SQL CONNECT TO        → DatabaseDataLayer.query()
```

## Contributing

When extending this skill:

1. Add new patterns to appropriate reference markdown files
2. Include both SAS and Python examples
3. Document key differences and gotchas
4. Provide decision criteria for when to use each approach
5. Add validation test patterns where applicable

## License

This is a Claude Code skill for internal use with Claude Code CLI.

## References

- [SAS Documentation](https://documentation.sas.com/)
- [pandas Documentation](https://pandas.pydata.org/docs/)
- [statsmodels Documentation](https://www.statsmodels.org/)
- [numpy Documentation](https://numpy.org/doc/)
