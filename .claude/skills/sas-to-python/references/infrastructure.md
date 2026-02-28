# Execution, Data Access & Streamlit Integration

## Table of Contents
1. [Project Structure](#project-structure)
2. [Python Execution Environment](#execution)
3. [Data Access Abstraction Layer](#data-access)
4. [BigQuery Connectivity](#bigquery)
5. [Replacing SAS LIBNAME/PROC SQL CONNECT](#replacing-libname)
6. [Streamlit GUI](#streamlit)
7. [End-to-End Example](#e2e-example)
8. [Configuration & Secrets Management](#config)
9. [Dependencies](#dependencies)

---

## 1. Project Structure {#project-structure}

Converted SAS programs should live in a structured Python project:

```
sas_migration/
├── pyproject.toml              # dependencies (or requirements.txt)
├── .env                        # secrets (never commit)
├── config.yaml                 # runtime config (project, dataset, paths)
├── src/
│   ├── __init__.py
│   ├── data_access/            # pluggable data layer (from skill)
│   │   ├── __init__.py
│   │   ├── base.py             # DataLayer ABC + DatabaseDataLayer
│   │   ├── file_backend.py     # CSV / JSON / Parquet
│   │   ├── bigquery_backend.py # Google BigQuery
│   │   ├── oracle_backend.py   # Oracle via oracledb
│   │   ├── mssql_backend.py    # SQL Server via pyodbc
│   │   └── factory.py          # create_data_layer(config)
│   ├── sas_dates.py            # date conversion utilities (from skill)
│   ├── converted/              # converted SAS programs
│   │   ├── __init__.py
│   │   ├── program_one.py      # was program_one.sas
│   │   ├── program_two.py      # was program_two.sas
│   │   └── ...
│   └── pipeline.py             # orchestrates program execution order
├── tests/
│   ├── conftest.py             # shared fixtures, BigQuery test helpers
│   ├── test_program_one.py
│   └── test_program_two.py
├── app.py                      # Streamlit entry point
└── scripts/
    ├── compare_outputs.py      # validation tool (from skill)
    └── run_pipeline.py         # CLI entry point
```

---

## 2. Python Execution Environment {#execution}

### SAS Execution Model vs Python

| SAS Concept | Python Equivalent |
|---|---|
| SAS session (work library) | Python process (in-memory DataFrames) |
| AUTOEXEC.SAS | `config.yaml` + environment variables |
| LIBNAME (file-based) | File paths in config |
| LIBNAME (database) | SQLAlchemy engine / BigQuery client |
| `%include` | `import` |
| SAS batch mode (`sas -batch`) | `python run_pipeline.py` |
| SAS EG / SAS Studio | Streamlit app |

### Running Converted Code

**Option A: Direct script execution**
```bash
python -m src.converted.program_one
```

**Option B: Pipeline orchestration**
```bash
python scripts/run_pipeline.py --config config.yaml --steps all
python scripts/run_pipeline.py --config config.yaml --steps program_one,program_two
```

**Option C: Streamlit GUI**
```bash
streamlit run app.py
```

### Pipeline Runner Pattern

Each converted SAS program should expose a standard interface:

```python
# src/converted/program_one.py
"""Converted from: program_one.sas"""

import pandas as pd
from data_access import DataLayer


def run(dl: DataLayer, params: dict) -> dict[str, pd.DataFrame]:
    """Execute this program's logic.

    Args:
        dl: Data layer for reading/writing (any backend).
        params: Runtime parameters (dates, thresholds, etc.)

    Returns:
        Dict of output dataset name → DataFrame.
    """
    # Read input — works identically whether dl is file, BigQuery, Oracle, or MSSQL
    raw = dl.read_table("input_table")

    # ... conversion logic ...

    output = raw.groupby("region")["amount"].sum().reset_index()

    # Write output
    dl.write_table(output, "output_table")

    return {"output": output}
```

---

## 3. Data Access Abstraction Layer {#data-access}

In SAS, `LIBNAME` abstracts where data lives — files, databases, anything — so programs just reference dataset names without caring about the underlying storage. The `data_access` package provides the same capability for Python.

### Class Hierarchy

```
DataLayer (ABC)               — universal read / write / exists / list
├── FileDataLayer             — CSV, JSON, Parquet files in a directory
└── DatabaseDataLayer (ABC)   — adds SQL: query / get_scalar / get_list
    ├── BigQueryDataLayer     — Google BigQuery
    ├── OracleDataLayer       — Oracle via oracledb + SQLAlchemy
    └── MSSQLDataLayer        — SQL Server via pyodbc + SQLAlchemy
```

### Core Interface (DataLayer)

Every backend implements these four methods:

| Method | Signature | SAS Equivalent |
|--------|-----------|----------------|
| `read_table` | `(name, columns?, where?, limit?) → DataFrame` | `SET lib.dataset` |
| `write_table` | `(df, name, if_exists?) → None` | `DATA lib.output; SET …;` |
| `table_exists` | `(name) → bool` | `%sysfunc(exist(lib.ds))` |
| `list_tables` | `() → list[str]` | `PROC DATASETS lib=…` |

Database backends (`DatabaseDataLayer`) add:

| Method | Signature | SAS Equivalent |
|--------|-----------|----------------|
| `query` | `(sql, params?, max_rows?) → DataFrame` | `PROC SQL CONNECT TO …` |
| `get_scalar` | `(sql, params?) → value` | `SELECT val INTO :var` |
| `get_list` | `(sql, params?) → list` | `SELECT col INTO :v1-:vN` |

### Quick Start

```python
from data_access import create_data_layer

# Option 1: File-based (CSV/JSON/Parquet in a directory)
dl = create_data_layer({
    "type": "file",
    "base_path": "/data/sas_migration",
    "default_format": "csv",
})

# Option 2: BigQuery
dl = create_data_layer({
    "type": "bigquery",
    "project": "actuarial-prod",
    "default_dataset": "phi_model",
    "location": "EU",
})

# Option 3: Oracle
dl = create_data_layer({
    "type": "oracle",
    "host": "oracle-server.company.com",
    "port": 1521,
    "service_name": "PRODDB",
    "user": "myuser",
    "password": "mypass",
    "schema": "SAS_SCHEMA",
})

# Option 4: SQL Server
dl = create_data_layer({
    "type": "mssql",
    "host": "sql-server.company.com",
    "database": "SAS_Migration",
    "user": "myuser",
    "password": "mypass",
})

# All backends use the same interface
df = dl.read_table("sales")
dl.write_table(output_df, "summary")
print(dl.list_tables())
```

### Converted Program Interface

Programs accept a `DataLayer` instead of a specific backend, so the same code runs against files, BigQuery, Oracle, or MSSQL:

```python
from data_access import DataLayer

def run(dl: DataLayer, params: dict) -> dict[str, pd.DataFrame]:
    raw = dl.read_table("input_table")
    # ... processing ...
    dl.write_table(output, "output_table")
    return {"output": output}
```

When a program needs SQL, it can use `isinstance` to check for database capability:

```python
from data_access import DatabaseDataLayer

def run(dl: DataLayer, params: dict) -> dict[str, pd.DataFrame]:
    if isinstance(dl, DatabaseDataLayer):
        # Use SQL for complex queries
        df = dl.query("SELECT ... FROM ... WHERE ...", params={...})
    else:
        # Fall back to read_table + pandas filtering
        df = dl.read_table("source", where="status == 'ACTIVE'")
    ...
```

### File Backend Details

`FileDataLayer` maps table names to files in a directory:

- **Auto-detection priority**: Parquet > CSV > JSON — `read_table("sales")` picks the best available format
- **Write format**: Controlled by `default_format` config (default: `"csv"`)
- **Filtering**: The `where` parameter uses pandas `DataFrame.query()` syntax (not SQL)
- **Append**: `write_table(df, "name", if_exists="append")` loads the existing file, concatenates, and rewrites

```python
# SAS: libname mylib '/data/files';
# SAS: data work.df; set mylib.sales; where region = 'NORTH'; run;
dl = FileDataLayer(base_path="/data/files")
df = dl.read_table("sales", where="region == 'NORTH'")
```

### Configuration via config.yaml

```yaml
# File backend
data_layer:
  type: file
  base_path: /data/sas_migration
  default_format: csv

# BigQuery backend
data_layer:
  type: bigquery
  project: actuarial-prod
  default_dataset: phi_model
  location: EU

# Oracle backend
data_layer:
  type: oracle
  host: oracle-server.company.com
  port: 1521
  service_name: PRODDB
  user: ${ORACLE_USER}
  password: ${ORACLE_PASSWORD}
  schema: SAS_DATA

# MSSQL backend
data_layer:
  type: mssql
  host: sql-server.company.com
  port: 1433
  database: SAS_Migration
  driver: ODBC Driver 18 for SQL Server
  user: ${MSSQL_USER}
  password: ${MSSQL_PASSWORD}
  schema: dbo
```

Load and use:

```python
import yaml
from data_access import create_data_layer

with open("config.yaml") as f:
    cfg = yaml.safe_load(f)

dl = create_data_layer(cfg["data_layer"])
```

### Registering Custom Backends

Extend the factory with your own backends:

```python
from data_access import register_backend

register_backend("snowflake", "my_backends.snowflake", "SnowflakeDataLayer")
dl = create_data_layer({"type": "snowflake", "account": "xy12345", ...})
```

---

## 4. BigQuery Connectivity {#bigquery}

### Install Dependencies

```bash
pip install google-cloud-bigquery pandas-gbq db-dtypes pyarrow
```

### Authentication

Three options depending on environment:

```python
# Option 1: Service account key file (recommended for servers)
# Set env var: GOOGLE_APPLICATION_CREDENTIALS=/path/to/key.json

# Option 2: User credentials (for local development)
# Run once: gcloud auth application-default login

# Option 3: Explicit credentials in code
from google.oauth2 import service_account
credentials = service_account.Credentials.from_service_account_file("key.json")
```

### Data Layer Module

```python
# src/data_layer.py
"""BigQuery data access layer — replaces SAS LIBNAME and PROC SQL CONNECT."""

import logging
from typing import Optional

import pandas as pd
from google.cloud import bigquery

logger = logging.getLogger(__name__)


class BigQueryLayer:
    """Manages BigQuery connectivity for converted SAS programs.

    Replaces:
        - LIBNAME engine for database access
        - PROC SQL CONNECT TO / DISCONNECT FROM
        - Macro variables resolved from SQL queries
    """

    def __init__(
        self,
        project: str,
        default_dataset: str | None = None,
        credentials: object | None = None,
        location: str = "EU",
    ):
        self.project = project
        self.default_dataset = default_dataset
        self.location = location
        self.client = bigquery.Client(
            project=project,
            credentials=credentials,
            location=location,
        )
        logger.info("BigQuery client initialised for project=%s", project)

    def _resolve_table(self, table_ref: str) -> str:
        """Resolve table reference, prepending default dataset if needed."""
        parts = table_ref.split(".")
        if len(parts) == 1 and self.default_dataset:
            return f"{self.project}.{self.default_dataset}.{table_ref}"
        elif len(parts) == 2:
            return f"{self.project}.{table_ref}"
        return table_ref  # already fully qualified

    def query(
        self,
        sql: str,
        params: dict | None = None,
        max_rows: int | None = None,
    ) -> pd.DataFrame:
        """Execute SQL and return results as DataFrame.

        Replaces: PROC SQL; CONNECT TO; SELECT * FROM CONNECTION TO ...

        Args:
            sql: BigQuery SQL query string.
            params: Query parameters (use @param_name in SQL).
            max_rows: Optional row limit.

        Returns:
            Query results as pandas DataFrame.
        """
        job_config = bigquery.QueryJobConfig()

        if params:
            job_config.query_parameters = [
                bigquery.ScalarQueryParameter(k, _infer_bq_type(v), v)
                for k, v in params.items()
            ]

        if self.default_dataset:
            job_config.default_dataset = (
                f"{self.project}.{self.default_dataset}"
            )

        logger.info("Executing query: %s...", sql[:100])
        result = self.client.query(sql, job_config=job_config).to_dataframe()

        if max_rows:
            result = result.head(max_rows)

        logger.info("Query returned %d rows, %d columns", *result.shape)
        return result

    def read_table(
        self,
        table_ref: str,
        columns: list[str] | None = None,
        where: str | None = None,
        limit: int | None = None,
    ) -> pd.DataFrame:
        """Read an entire table or view into a DataFrame.

        Replaces: SET lib.dataset; or PROC SQL SELECT * FROM lib.dataset;

        Args:
            table_ref: Table name. Can be "table", "dataset.table",
                       or "project.dataset.table".
            columns: Optional list of columns to select.
            where: Optional WHERE clause (without the WHERE keyword).
            limit: Optional row limit.
        """
        fq_table = self._resolve_table(table_ref)
        col_str = ", ".join(columns) if columns else "*"
        sql = f"SELECT {col_str} FROM `{fq_table}`"
        if where:
            sql += f" WHERE {where}"
        if limit:
            sql += f" LIMIT {limit}"
        return self.query(sql)

    def write_table(
        self,
        df: pd.DataFrame,
        table_ref: str,
        if_exists: str = "replace",
    ) -> None:
        """Write DataFrame to BigQuery table.

        Replaces: DATA lib.output_dataset; SET ...; RUN;
                  or PROC SQL CREATE TABLE lib.output AS ...

        Args:
            df: DataFrame to write.
            table_ref: Destination table reference.
            if_exists: 'replace', 'append', or 'fail'.
        """
        fq_table = self._resolve_table(table_ref)
        disposition_map = {
            "replace": bigquery.WriteDisposition.WRITE_TRUNCATE,
            "append": bigquery.WriteDisposition.WRITE_APPEND,
            "fail": bigquery.WriteDisposition.WRITE_EMPTY,
        }

        job_config = bigquery.LoadJobConfig(
            write_disposition=disposition_map[if_exists],
        )

        logger.info("Writing %d rows to %s (%s)", len(df), fq_table, if_exists)
        job = self.client.load_table_from_dataframe(
            df, fq_table, job_config=job_config
        )
        job.result()  # wait for completion
        logger.info("Write complete: %s", fq_table)

    def table_exists(self, table_ref: str) -> bool:
        """Check if a table exists. Replaces: %sysfunc(exist(lib.ds))"""
        try:
            self.client.get_table(self._resolve_table(table_ref))
            return True
        except Exception:
            return False

    def get_scalar(self, sql: str, params: dict | None = None):
        """Execute query and return single scalar value.

        Replaces: PROC SQL; SELECT value INTO :macro_var FROM ...;
        """
        df = self.query(sql, params)
        if df.empty:
            return None
        return df.iloc[0, 0]

    def get_list(
        self, sql: str, params: dict | None = None
    ) -> list:
        """Execute query and return first column as list.

        Replaces: SELECT col INTO :var1 - :varN FROM ...;
        or:       SELECT col INTO :varlist SEPARATED BY ' ' FROM ...;
        """
        df = self.query(sql, params)
        if df.empty:
            return []
        return df.iloc[:, 0].tolist()


def _infer_bq_type(value) -> str:
    """Infer BigQuery parameter type from Python value."""
    if isinstance(value, int):
        return "INT64"
    elif isinstance(value, float):
        return "FLOAT64"
    elif isinstance(value, str):
        return "STRING"
    elif isinstance(value, bool):
        return "BOOL"
    else:
        return "STRING"
```

---

## 5. Replacing SAS LIBNAME / PROC SQL CONNECT {#replacing-libname}

### LIBNAME → BigQueryLayer

**SAS:**
```sas
libname mydb bigquery project='my-project' dataset='my_dataset';

data mydb.output;
    set mydb.input;
    where status = 'ACTIVE';
run;
```

**Python:**
```python
bq = BigQueryLayer(project="my-project", default_dataset="my_dataset")

input_df = bq.read_table("input", where="status = 'ACTIVE'")
# ... process ...
bq.write_table(output_df, "output")
```

### PROC SQL CONNECT TO → bq.query()

**SAS:**
```sas
proc sql;
    connect to bigquery(project='my-project');
    create table work.extract as
    select * from connection to bigquery(
        select account_id, sum(amount) as total
        from my_dataset.transactions
        where txn_date >= '2024-01-01'
        group by account_id
    );
    disconnect from bigquery;
quit;
```

**Python:**
```python
extract = bq.query("""
    SELECT account_id, SUM(amount) AS total
    FROM my_dataset.transactions
    WHERE txn_date >= @start_date
    GROUP BY account_id
""", params={"start_date": "2024-01-01"})
```

### SELECT INTO (macro variables) → get_scalar / get_list

**SAS:**
```sas
proc sql noprint;
    select count(*) into :n_obs from mydb.accounts;
    select distinct region into :regions separated by ',' from mydb.accounts;
quit;
```

**Python:**
```python
n_obs = bq.get_scalar("SELECT COUNT(*) FROM accounts")
regions = bq.get_list("SELECT DISTINCT region FROM accounts")
```

---

## 6. Streamlit GUI {#streamlit}

### Install

```bash
pip install streamlit plotly
```

### App Structure

```python
# app.py
"""Streamlit GUI for running converted SAS programs.

Replaces SAS Enterprise Guide / SAS Studio as the user interface.

Run with: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import logging
import traceback
from datetime import date

from src.data_layer import BigQueryLayer
from src.converted import program_one, program_two  # converted SAS programs

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Page config ---
st.set_page_config(page_title="SAS Migration Runner", layout="wide")
st.title("SAS Migration Runner")

# --- Sidebar: Configuration ---
with st.sidebar:
    st.header("Configuration")
    project = st.text_input("GCP Project", value="my-project")
    dataset = st.text_input("Default Dataset", value="my_dataset")
    location = st.selectbox("Location", ["EU", "US"])

    st.divider()
    st.header("Parameters")
    run_date = st.date_input("Run Date", value=date.today())
    threshold = st.number_input("Threshold", value=0.5, step=0.1)

# --- Initialise BigQuery connection ---
@st.cache_resource
def get_bq_client(project: str, dataset: str, location: str):
    """Cache the BigQuery client across reruns."""
    return BigQueryLayer(
        project=project,
        default_dataset=dataset,
        location=location,
    )

bq = get_bq_client(project, dataset, location)

# --- Program selection and execution ---
PROGRAMS = {
    "Program One": program_one,
    "Program Two": program_two,
}

selected = st.multiselect(
    "Select programs to run",
    options=list(PROGRAMS.keys()),
)

params = {
    "run_date": run_date.isoformat(),
    "threshold": threshold,
}

if st.button("Run Selected Programs", type="primary", disabled=not selected):
    for name in selected:
        module = PROGRAMS[name]
        st.subheader(f"Running: {name}")

        progress = st.progress(0, text=f"Starting {name}...")
        log_container = st.expander("Execution Log", expanded=False)

        try:
            progress.progress(10, text="Executing...")
            results = module.run(bq=bq, params=params)
            progress.progress(100, text="Complete ✅")

            # Display outputs
            for ds_name, df in results.items():
                st.write(f"**{ds_name}**: {len(df):,} rows × {len(df.columns)} columns")

                col1, col2 = st.columns([3, 1])
                with col1:
                    st.dataframe(df.head(100), use_container_width=True)
                with col2:
                    st.write("**Summary:**")
                    st.write(f"Rows: {len(df):,}")
                    for col in df.select_dtypes("number").columns[:5]:
                        st.metric(f"Mean {col}", f"{df[col].mean():.2f}")

                # Download button
                csv = df.to_csv(index=False)
                st.download_button(
                    f"Download {ds_name}.csv",
                    csv,
                    file_name=f"{ds_name}.csv",
                    mime="text/csv",
                )
            st.success(f"{name} completed successfully")

        except Exception as e:
            progress.progress(100, text="Failed ❌")
            st.error(f"Error in {name}: {e}")
            with log_container:
                st.code(traceback.format_exc())

# --- Data Explorer (replaces PROC PRINT / VIEWTABLE) ---
st.divider()
st.header("Data Explorer")

explore_table = st.text_input(
    "Table name (dataset.table)",
    placeholder="my_dataset.my_table",
)

if explore_table and st.button("Preview"):
    try:
        preview = bq.read_table(explore_table, limit=1000)
        st.write(f"**{explore_table}**: {len(preview):,} rows shown (limited to 1000)")
        st.dataframe(preview, use_container_width=True)

        # Basic stats (replaces PROC MEANS)
        if st.checkbox("Show summary statistics"):
            st.write(preview.describe())
    except Exception as e:
        st.error(f"Error reading table: {e}")
```

### Running the App

```bash
# Local development
streamlit run app.py

# With specific port
streamlit run app.py --server.port 8501

# Production (headless)
streamlit run app.py --server.headless true --server.address 0.0.0.0
```

### Key Streamlit Features That Replace SAS Functionality

| SAS Feature | Streamlit Equivalent |
|---|---|
| SAS EG parameter prompts | `st.text_input`, `st.date_input`, `st.number_input` |
| PROC PRINT / VIEWTABLE | `st.dataframe()` |
| ODS output / PDF export | `st.download_button()` with CSV/Excel export |
| SAS log window | `st.expander("Log")` + `st.code()` |
| PROC SGPLOT / GPLOT | `st.plotly_chart()` or `st.line_chart()` |
| SAS stored process | Function in `src/converted/` triggered by button |
| SAS EG process flow | `st.multiselect` + sequential execution |

---

## 7. End-to-End Example {#e2e-example}

### SAS Original

```sas
%let run_date = 01JAN2024;
libname bq bigquery project='actuarial-prod' dataset='phi_model';

%macro monthly_report(run_date=);
    proc sql;
        connect to bigquery;
        create table work.policies as
        select * from connection to bigquery(
            select policy_id, status, premium, inception_date
            from phi_model.active_policies
            where valuation_date = @run_date
        );
        disconnect from bigquery;
    quit;

    proc means data=work.policies noprint;
        class status;
        var premium;
        output out=work.summary sum=total_premium mean=avg_premium n=count;
    run;

    data bq.monthly_summary;
        set work.summary;
        run_date = "&run_date"d;
    run;
%mend;
%monthly_report(run_date=&run_date);
```

### Python Conversion

```python
# src/converted/monthly_report.py
"""
Converted from: monthly_report.sas
Conversion date: 2024-01-15
SAS constructs: %macro, PROC SQL CONNECT TO, PROC MEANS, DATA step
Validation status: VALIDATED
"""

import pandas as pd
import logging
from data_access import DataLayer, DatabaseDataLayer

logger = logging.getLogger(__name__)


def run(dl: DataLayer, params: dict) -> dict[str, pd.DataFrame]:
    """Generate monthly PHI portfolio summary.

    Args:
        dl: Data layer (any backend — file, BigQuery, Oracle, MSSQL).
        params: Must include 'run_date' (YYYY-MM-DD string).

    Returns:
        Dict with 'policies' and 'summary' DataFrames.
    """
    run_date = params["run_date"]

    # Read input — use SQL if available, otherwise read_table
    if isinstance(dl, DatabaseDataLayer):
        policies = dl.query(
            """
            SELECT policy_id, status, premium, inception_date
            FROM active_policies
            WHERE valuation_date = :run_date
            """,
            params={"run_date": run_date},
        )
    else:
        policies = dl.read_table(
            "active_policies",
            where=f"valuation_date == '{run_date}'",
        )
    logger.info("Loaded %d active policies for %s", len(policies), run_date)

    # PROC MEANS → groupby().agg()
    summary = (
        policies.groupby("status")["premium"]
        .agg(
            total_premium="sum",
            avg_premium="mean",
            count="count",
        )
        .reset_index()
    )
    summary["run_date"] = pd.Timestamp(run_date)

    # Write output
    dl.write_table(summary, "monthly_summary", if_exists="replace")
    logger.info("Wrote %d summary rows to monthly_summary", len(summary))

    return {"policies": policies, "summary": summary}
```

---

## 8. Configuration & Secrets Management {#config}

### config.yaml

```yaml
# Runtime configuration — replaces SAS AUTOEXEC and %let statements

# Data layer — choose one backend (see §3 Data Access Abstraction Layer)
data_layer:
  type: bigquery
  project: "actuarial-prod"
  default_dataset: "phi_model"
  location: "EU"

parameters:
  default_threshold: 0.5
  output_format: "csv"

paths:
  data_dir: "/data/sas_migration"
  output_dir: "/data/sas_migration/output"
  log_dir: "/data/sas_migration/logs"
```

### Loading Config

```python
import yaml
from pathlib import Path

def load_config(path: str = "config.yaml") -> dict:
    """Load runtime configuration. Replaces SAS AUTOEXEC.SAS."""
    with open(path) as f:
        return yaml.safe_load(f)
```

### Secrets (.env)

```bash
# .env — NEVER commit this
GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account-key.json
# OR for user-based auth, just run: gcloud auth application-default login
```

---

## 9. Dependencies {#dependencies}

### requirements.txt

```
# Core
pandas>=2.0
numpy>=1.24
pyarrow>=12.0
sqlalchemy>=2.0
pyyaml>=6.0
python-dotenv>=1.0
pytest>=7.0

# Statistical PROCs
scipy>=1.10
statsmodels>=0.14
scikit-learn>=1.3

# Streamlit GUI
streamlit>=1.30
plotly>=5.15

# Data access backends (install only what you need)
# BigQuery:
google-cloud-bigquery>=3.10
pandas-gbq>=0.19
db-dtypes>=1.1
# Oracle:
oracledb>=2.0
# SQL Server:
pyodbc>=5.0
```

### Install

```bash
# Core + all backends
pip install -r requirements.txt

# Or install only the backend you need
pip install pandas numpy pyarrow sqlalchemy pyyaml                # core
pip install google-cloud-bigquery pandas-gbq db-dtypes            # + BigQuery
pip install oracledb                                               # + Oracle
pip install pyodbc                                                 # + MSSQL

# BigQuery auth setup (one-time)
gcloud auth application-default login
```
