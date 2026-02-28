# SAS Workbench — Desktop Experience Plan

## Overview

A Streamlit-based interactive desktop experience called **SAS Workbench** that gives SAS users a familiar write → execute → view results → iterate workflow in Python. Serves both analysts (who run converted programs) and developers (who write/convert code).

Run locally with `streamlit run workbench.py` — feels like a desktop app, no deployment needed.

---

## 1. Core Design: Mapping the SAS Workflow

### What SAS Users Know

```
SAS Enterprise Guide / SAS Studio
┌─────────────────────────────────────────────────────┐
│  [Code Editor]        │  [Log Window]               │
│  - Write SAS code     │  - Errors, warnings, notes  │
│  - F3/F8 to submit    │  - Row counts, timings      │
│                       │                             │
├───────────────────────┤─────────────────────────────│
│  [Results Viewer]     │  [Data/Output]              │
│  - PROC output        │  - VIEWTABLE                │
│  - ODS tables         │  - Browse datasets          │
│  - Plots              │  - Filter/sort              │
└─────────────────────────────────────────────────────┘
Sidebar: Libraries (datasets), Process Flow, Tasks
```

### What We Build

```
SAS Workbench (Streamlit)
┌─────────────────────────────────────────────────────┐
│  🔧 SAS Workbench                    [⚙ Settings]  │
├──────────┬──────────────────────────────────────────┤
│          │                                          │
│ Sidebar  │  Tab: [Code] [Programs] [Data] [Ref]    │
│          │                                          │
│ ┌──────┐ │  ┌─────────────────────────────────────┐ │
│ │Data  │ │  │  Code Editor (streamlit-ace)        │ │
│ │Source│ │  │  - Python syntax highlighting       │ │
│ │      │ │  │  - Ctrl+Enter to run                │ │
│ │BQ/   │ │  │  - SAS comment hints                │ │
│ │Local │ │  └─────────────────────────────────────┘ │
│ │      │ │  ┌─────────────────────────────────────┐ │
│ ├──────┤ │  │  Output Panel                       │ │
│ │Params│ │  │  - DataFrames (st.dataframe)        │ │
│ │      │ │  │  - Plots (plotly)                   │ │
│ │Date  │ │  │  - Statistics tables                │ │
│ │Thresh│ │  │  - Download buttons                 │ │
│ │      │ │  ├─────────────────────────────────────┤ │
│ ├──────┤ │  │  Log / Console                      │ │
│ │Vars  │ │  │  - Execution log                    │ │
│ │      │ │  │  - Errors highlighted in red        │ │
│ │df    │ │  │  - Timing information               │ │
│ │result│ │  │  - Row counts                       │ │
│ └──────┘ │  └─────────────────────────────────────┘ │
└──────────┴──────────────────────────────────────────┘
```

---

## 2. Application Architecture

### File Structure

```
sas_migration/
├── workbench.py                 # Main Streamlit entry point
├── workbench/
│   ├── __init__.py
│   ├── code_runner.py           # Safe code execution engine
│   ├── data_sources.py          # Unified data access (BQ + local)
│   ├── session_state.py         # Session/variable management
│   ├── components/
│   │   ├── __init__.py
│   │   ├── code_editor.py       # Code editor panel (streamlit-ace)
│   │   ├── output_panel.py      # Results/output display
│   │   ├── log_panel.py         # Execution log viewer
│   │   ├── data_explorer.py     # Data browser/viewer
│   │   ├── variable_inspector.py # Variable/DataFrame inspector
│   │   ├── program_runner.py    # Run converted programs
│   │   └── sas_reference.py     # SAS→Python quick reference
│   └── styles/
│       └── workbench.css        # Custom styling
├── src/
│   ├── data_layer.py            # BigQuery layer (existing)
│   ├── sas_dates.py             # Date utilities (existing)
│   └── converted/               # Converted SAS programs
├── scripts/
│   └── compare_outputs.py       # Validation tool (existing)
├── config.yaml
└── requirements.txt
```

### Dependencies

```
# requirements.txt additions for workbench
streamlit>=1.30
streamlit-ace>=0.1.1            # Code editor component
plotly>=5.15                     # Interactive charts
pandas>=2.0
openpyxl>=3.1                   # Excel file support
pyreadstat>=1.2                 # SAS7BDAT file reading
google-cloud-bigquery>=3.10     # BigQuery (optional)
pandas-gbq>=0.19                # BigQuery pandas integration
db-dtypes>=1.1
pyarrow>=12.0
```

---

## 3. Feature Specifications

### 3.1 Code Editor Tab — The Interactive Coding Experience

This is the heart of the write → execute → see results → iterate loop.

**Editor Component** (using `streamlit-ace`):
- Python syntax highlighting with SAS-aware comment templates
- Auto-indent, bracket matching, line numbers
- Configurable theme (monokai, github, solarized — pick what feels right)
- Font size control in sidebar settings
- Pre-loaded code templates for common SAS→Python patterns

**Execution Model**:
- "Run" button executes the entire editor content
- Code runs in a managed namespace (like a persistent SAS session)
- Variables persist between runs (like the SAS WORK library)
- `exec()` with a managed globals dict — variables carry over
- Clear workspace button to reset (like restarting SAS session)

**Output Display** (below the editor):
- Any DataFrame assigned in code → rendered as interactive `st.dataframe()`
- Any plot created → rendered inline (matplotlib, plotly, seaborn all supported)
- Print statements → captured and shown in the log panel
- Errors → shown in red with traceback in the log panel
- Timing info → "Executed in 1.23s" shown after each run

**Variable Inspector** (sidebar):
- Lists all variables in the current session namespace
- Shows type, shape/size for each
- Click a DataFrame name → preview it in the output panel
- Equivalent to the SAS Explorer window showing WORK library contents

**SAS Comment Hints**:
- Templates include SAS→Python mapping comments:
  ```python
  # SAS: proc means data=input noprint;
  #      class region; var premium;
  #      output out=summary sum= mean= n=;
  # Python equivalent:
  summary = input.groupby("region")["premium"].agg(["sum", "mean", "count"]).reset_index()
  ```

### 3.2 Programs Tab — Run Converted SAS Programs

For analysts who just need to run programs (not write code).

- Dropdown/multiselect of available converted programs from `src/converted/`
- Parameter inputs auto-generated from program signatures
- "Run" button with progress bar
- Results displayed as DataFrames with download buttons (CSV, Excel)
- Execution log in expandable section
- Equivalent to SAS Enterprise Guide "Process Flow" — select programs, set parameters, run

### 3.3 Data Explorer Tab — Browse and Inspect Data

Replaces SAS VIEWTABLE, PROC PRINT, PROC CONTENTS, PROC MEANS.

**Data Sources** (configured in sidebar):
- **BigQuery**: Connect to project/dataset, browse tables, preview data
- **Local Files**: Upload or browse CSV, Excel, Parquet, SAS7BDAT files
- **Session DataFrames**: Browse variables from the code editor session

**Viewer Features**:
- Interactive DataFrame display with sorting and filtering
- Column type information (like PROC CONTENTS)
- Summary statistics toggle (like PROC MEANS — count, mean, std, min, max, percentiles)
- Frequency tables for categorical columns (like PROC FREQ)
- Row count, column count, memory usage
- Download as CSV/Excel
- Search/filter within the data

### 3.4 SAS Reference Tab — Learning Aid

Quick-reference panel for SAS→Python patterns. Pulls from existing skill documentation.

- Searchable reference cards organized by category:
  - DATA step patterns → pandas equivalents
  - PROC SQL → pandas/SQL equivalents
  - PROC SORT, MEANS, FREQ, TRANSPOSE → pandas equivalents
  - Macro facility → Python functions/f-strings
  - Date handling → sas_dates.py utilities
- Each card shows SAS code on the left, Python on the right
- "Copy to editor" button to paste Python pattern into the code editor
- Links to detailed documentation in the reference files

---

## 4. Data Sources — Unified Access Layer

### Design: `workbench/data_sources.py`

A unified interface that abstracts BigQuery and local file access behind a common API. This is what the code editor session uses.

```python
class DataSource:
    """Unified data access for the workbench.

    Provides a consistent interface whether data comes from
    BigQuery, local files, or the current session.
    """

    def read(source: str) -> pd.DataFrame:
        """Smart reader that detects source type.

        - "bq://project.dataset.table" → BigQuery
        - "/path/to/file.csv" → local CSV
        - "/path/to/file.sas7bdat" → SAS data file
        - "session://df_name" → current session variable
        """

    def list_tables() -> list[str]:
        """List available tables/files."""

    def describe(source: str) -> dict:
        """Get metadata (columns, types, row count)."""
```

### Local File Support

| Format | Library | SAS Equivalent |
|--------|---------|----------------|
| CSV | `pd.read_csv()` | PROC IMPORT CSV |
| Excel (.xlsx) | `pd.read_excel()` (openpyxl) | PROC IMPORT EXCEL |
| SAS7BDAT | `pd.read_sas()` or `pyreadstat` | LIBNAME (file) |
| Parquet | `pd.read_parquet()` | N/A |
| SQLite | `pd.read_sql()` | LIBNAME SQLite |

### BigQuery Support

Reuses the existing `BigQueryLayer` from `src/data_layer.py`. Connection configured in sidebar:
- Project ID
- Default dataset
- Location (EU/US)
- Auth via `gcloud auth application-default login`

---

## 5. Code Execution Engine

### Design: `workbench/code_runner.py`

The execution engine provides a safe, persistent Python session — analogous to a running SAS session.

**Key behaviors:**

1. **Persistent namespace**: Variables survive between executions (like SAS WORK library)
2. **Pre-loaded utilities**: `pd`, `np`, `bq` (BigQuery layer), `sas_date()`, `plt` available by default
3. **Output capture**: stdout, stderr, and return values all captured
4. **DataFrame detection**: Any new/modified DataFrames automatically shown in output
5. **Error handling**: Tracebacks captured and displayed, session not corrupted
6. **Timing**: Each execution timed and reported

```python
class CodeRunner:
    """Persistent Python execution environment.

    Analogous to a SAS session — variables persist in the
    WORK library (namespace) between submissions.
    """

    def __init__(self):
        self.namespace = {}      # The "WORK library"
        self.history = []        # Execution history
        self.log = []            # Captured log output
        self._preload()          # Load pd, np, bq, etc.

    def execute(self, code: str) -> ExecutionResult:
        """Execute code in the persistent namespace.

        Returns:
            ExecutionResult with stdout, stderr, new_dataframes,
            plots, timing, and success/error status.
        """

    def get_dataframes(self) -> dict[str, pd.DataFrame]:
        """List all DataFrames in the namespace (like SAS WORK library)."""

    def clear(self):
        """Reset the namespace (like restarting SAS session)."""
```

### Pre-loaded Namespace

When the workbench starts, these are available in the code editor:

```python
# Auto-imported — available immediately in the editor
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import plotly.express as px

# Data access
from src.data_layer import BigQueryLayer
bq = BigQueryLayer(...)  # configured from sidebar

# SAS utilities
from src.sas_dates import sas_date_to_python, python_to_sas_date

# Helper function
def read_data(source):
    """Read from BQ table, local file, or session variable."""
    ...
```

---

## 6. Session & Variable Management

### Design: `workbench/session_state.py`

Manages the "SAS session" concept — persistent state across interactions.

**Session Features**:
- Variables persist between code runs (like WORK library)
- Session can be saved/loaded (like SAS catalog)
- History of all executed code blocks (like SAS log history)
- Undo: re-run previous code blocks from history

**Variable Inspector** (sidebar panel):
- Real-time list of all variables in the session
- For DataFrames: shows name, shape (rows × cols), column names
- For scalars: shows name, type, value
- Click to preview any DataFrame
- Delete individual variables
- "Clear All" to reset session

---

## 7. Detailed Component Specifications

### 7.1 `workbench/components/code_editor.py`

```
┌─────────────────────────────────────────────────┐
│  Code Editor                     [▶ Run] [Clear]│
│ ┌─────────────────────────────────────────────┐ │
│ │ 1  import pandas as pd                      │ │
│ │ 2                                           │ │
│ │ 3  # Read data (was: SET lib.input;)        │ │
│ │ 4  df = bq.read_table("my_dataset.input")   │ │
│ │ 5                                           │ │
│ │ 6  # Summarize (was: PROC MEANS)            │ │
│ │ 7  summary = df.groupby("region")["amt"]    │ │
│ │ 8      .agg(["sum", "mean", "count"])       │ │
│ │ 9      .reset_index()                       │ │
│ │10                                           │ │
│ │11  summary                                  │ │
│ └─────────────────────────────────────────────┘ │
│                                                 │
│  Templates: [Data Step] [PROC MEANS] [PROC SQL] │
│             [PROC FREQ] [PROC SORT] [Plot]      │
└─────────────────────────────────────────────────┘
```

**Features:**
- `streamlit-ace` editor with Python mode, monokai theme
- Template buttons insert common SAS→Python patterns into the editor
- Run button executes code via `CodeRunner`
- Clear button resets editor content
- Editor height auto-adjusts or is resizable
- Keyboard shortcut: Ctrl+Enter to run (via streamlit-ace keybinding)

### 7.2 `workbench/components/output_panel.py`

```
┌─────────────────────────────────────────────────┐
│  Output                          Executed in 1.2s│
│ ┌─────────────────────────────────────────────┐ │
│ │  summary (4 rows × 4 columns)              │ │
│ │ ┌────────┬──────────┬──────────┬───────┐    │ │
│ │ │ region │ sum      │ mean     │ count │    │ │
│ │ ├────────┼──────────┼──────────┼───────┤    │ │
│ │ │ East   │ 125000   │ 2500.00  │ 50    │    │ │
│ │ │ West   │ 98000    │ 2450.00  │ 40    │    │ │
│ │ │ North  │ 87000    │ 2900.00  │ 30    │    │ │
│ │ │ South  │ 110000   │ 2750.00  │ 40    │    │ │
│ │ └────────┴──────────┴──────────┴───────┘    │ │
│ │  [Download CSV] [Download Excel] [Stats]    │ │
│ └─────────────────────────────────────────────┘ │
│                                                 │
│  ▶ Log (click to expand)                        │
│ ┌─────────────────────────────────────────────┐ │
│ │  INFO: Loaded 160 rows from my_dataset.input│ │
│ │  INFO: Summary: 4 groups, 160 total records │ │
│ └─────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────┘
```

**Features:**
- Auto-detects DataFrames in execution output → renders with `st.dataframe()`
- Plots rendered inline (matplotlib figures captured, plotly charts interactive)
- Print output shown as text
- Error output shown in red with full traceback
- Execution timing shown
- Download buttons for each output DataFrame
- Summary statistics toggle for DataFrames
- Log section (expandable) shows captured logging output

### 7.3 `workbench/components/data_explorer.py`

```
┌─────────────────────────────────────────────────┐
│  Data Explorer                                   │
│                                                  │
│  Source: [BigQuery ▼]  Table: [dataset.table   ] │
│  — or —                                          │
│  [Upload File] (CSV, Excel, SAS7BDAT, Parquet)   │
│  — or —                                          │
│  Session variable: [df ▼]                        │
│                                                  │
│  [Preview]  Rows: [1000]                         │
│                                                  │
│ ┌─────────────────────────────────────────────┐  │
│ │  my_dataset.input — 10,000 rows × 8 cols    │  │
│ │ ┌─────────┬────────┬─────────┬──────────┐   │  │
│ │ │ policy  │ region │ premium │ status   │   │  │
│ │ ├─────────┼────────┼─────────┼──────────┤   │  │
│ │ │ P001    │ East   │ 2500    │ ACTIVE   │   │  │
│ │ │ P002    │ West   │ 3100    │ ACTIVE   │   │  │
│ │ │ ...     │ ...    │ ...     │ ...      │   │  │
│ │ └─────────┴────────┴─────────┴──────────┘   │  │
│ └─────────────────────────────────────────────┘  │
│                                                  │
│  [x] Summary Statistics    [ ] Frequency Tables  │
│                                                  │
│ ┌─────────────────────────────────────────────┐  │
│ │  Column    Type    Non-Null  Mean    Std    │  │
│ │  premium   float   10000     2650    450    │  │
│ │  age       int     9850      42.3    12.1   │  │
│ │  ...                                        │  │
│ └─────────────────────────────────────────────┘  │
│                                                  │
│  [Download CSV] [Download Excel]                 │
└─────────────────────────────────────────────────┘
```

**Features:**
- Three data source modes: BigQuery table, uploaded file, session variable
- File upload supports CSV, Excel (.xlsx), SAS7BDAT, Parquet
- Interactive DataFrame display with column sorting
- PROC CONTENTS equivalent: column names, types, non-null counts
- PROC MEANS equivalent: summary statistics for numeric columns
- PROC FREQ equivalent: frequency tables for categorical columns (toggle)
- Download in multiple formats
- Row limit control for large datasets

### 7.4 `workbench/components/sas_reference.py`

```
┌─────────────────────────────────────────────────┐
│  SAS → Python Quick Reference                    │
│                                                  │
│  Search: [proc means              ]              │
│                                                  │
│  Category: [All ▼]                               │
│                                                  │
│ ┌─────────────────────────────────────────────┐  │
│ │  PROC MEANS / PROC SUMMARY                  │  │
│ │                                              │  │
│ │  SAS:                                        │  │
│ │  ┌────────────────────────────────────────┐  │  │
│ │  │ proc means data=input noprint;        │  │  │
│ │  │   class region;                       │  │  │
│ │  │   var premium;                        │  │  │
│ │  │   output out=summary sum= mean= n=;  │  │  │
│ │  │ run;                                  │  │  │
│ │  └────────────────────────────────────────┘  │  │
│ │                                              │  │
│ │  Python:                                     │  │
│ │  ┌────────────────────────────────────────┐  │  │
│ │  │ summary = (                           │  │  │
│ │  │   input                               │  │  │
│ │  │   .groupby("region")["premium"]       │  │  │
│ │  │   .agg(["sum", "mean", "count"])      │  │  │
│ │  │   .reset_index()                      │  │  │
│ │  │ )                                     │  │  │
│ │  └────────────────────────────────────────┘  │  │
│ │                                              │  │
│ │  [Copy Python to Editor]                     │  │
│ └─────────────────────────────────────────────┘  │
│                                                  │
│ ┌─────────────────────────────────────────────┐  │
│ │  PROC FREQ                                   │  │
│ │  SAS: proc freq data=input; tables x*y;     │  │
│ │  Python: pd.crosstab(input["x"], input["y"])│  │
│ │  [Copy Python to Editor]                     │  │
│ └─────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
```

**Content sourced from existing reference files:**
- `data-step-patterns.md` → DATA step cards
- `proc-patterns.md` → PROC cards
- `macro-patterns.md` → Macro cards
- `sas_dates.py` → Date handling cards

---

## 8. Implementation Phases

### Phase 1: Core Workbench (MVP)

**Goal:** Working code editor with execution and output display.

Files to create:
1. `workbench.py` — Main Streamlit app with tab layout
2. `workbench/code_runner.py` — Execution engine with persistent namespace
3. `workbench/session_state.py` — Variable/session management
4. `workbench/components/code_editor.py` — Ace editor with templates
5. `workbench/components/output_panel.py` — DataFrame + plot + log display

**Delivers:**
- Write Python code in the editor
- Click Run (or Ctrl+Enter) to execute
- See DataFrames, plots, and print output below the editor
- Variables persist between runs
- Execution log with timing
- Error display with traceback

### Phase 2: Data Access & Explorer

**Goal:** Browse and load data from BigQuery and local files.

Files to create:
1. `workbench/data_sources.py` — Unified data access layer
2. `workbench/components/data_explorer.py` — Data browser/viewer
3. `workbench/components/variable_inspector.py` — Session variable panel

**Delivers:**
- Data Explorer tab with BigQuery and file upload support
- SAS7BDAT file reading
- Summary statistics and frequency tables
- Variable inspector in sidebar
- Preview any DataFrame from the session

### Phase 3: Programs & Reference

**Goal:** Run converted programs and browse SAS reference.

Files to create:
1. `workbench/components/program_runner.py` — Program execution UI
2. `workbench/components/sas_reference.py` — Reference card browser

**Delivers:**
- Programs tab to select and run converted SAS programs
- Auto-generated parameter inputs
- SAS Reference tab with searchable pattern cards
- "Copy to editor" functionality

### Phase 4: Polish & Packaging

**Goal:** Production-ready experience.

Work items:
1. Custom CSS theming (`workbench/styles/workbench.css`)
2. Keyboard shortcuts documentation
3. Welcome/getting-started page for first-time users
4. Error messages with SAS-equivalent hints ("In SAS this would be like...")
5. `setup.sh` or `Makefile` for one-command installation
6. Optional: PyInstaller packaging for true desktop executable

---

## 9. Key Design Decisions

### Why Streamlit Over Other Options

| Consideration | Streamlit | JupyterLab | VS Code | Custom App |
|---------------|-----------|------------|---------|------------|
| Install complexity | `pip install` | Desktop installer | App + extensions | Build from source |
| Code editor | streamlit-ace (good) | Native (excellent) | Native (excellent) | Must build |
| Data viewing | st.dataframe (great) | Built-in (good) | Data Wrangler (great) | Must build |
| Custom UI | Full control | Extensions needed | Extensions needed | Full control |
| Familiar to SAS users | Medium | Medium | Low | High (if built well) |
| Dev effort | Low-Medium | Low (config only) | Low (config only) | Very High |
| Serves analysts | Yes (point and click) | Somewhat | No | Yes |
| Serves developers | Yes (code editor) | Yes (great) | Yes (great) | Depends |
| Self-contained | Yes | No (separate app) | No (separate app) | Yes |
| Extensible | Yes (Python) | Yes (JS/Python) | Yes (TypeScript) | Yes |

**Streamlit wins for our use case** because it serves both audiences, is self-contained, and has the right balance of development effort vs. capability. It's the only option that works well for analysts who just want to run programs AND developers who want to write code.

### Code Execution Safety

The code runner uses `exec()` with a managed namespace. This is appropriate because:
- This runs locally on the user's own machine
- It's equivalent to running a Python script or Jupyter notebook
- No multi-tenant concerns — single user, local execution
- Same security model as SAS (SAS also executes arbitrary code locally)

### Session Persistence

Variables persist in memory during the Streamlit session (like SAS WORK library):
- New variables created by code execution are added to the namespace
- Modified variables are updated in place
- "Clear Workspace" resets everything (like restarting SAS)
- No automatic disk persistence (same as SAS WORK)

---

## 10. UX Principles for SAS Users

1. **Familiar vocabulary**: Use "Submit" not "Run". Use "Log" not "Console". Use "Library" not "Namespace".
2. **SAS-equivalent hints**: When showing features, note what SAS construct they replace.
3. **Defaults matter**: Pre-load common imports (pd, np). Pre-configure BigQuery if config exists.
4. **Immediate feedback**: Show results instantly after execution. No extra clicks.
5. **Data-first**: Make it easy to see the data at every step. DataFrames rendered by default.
6. **Error messages that help**: When a pandas error occurs, suggest the SAS equivalent if possible.
7. **Templates over blank pages**: Offer code templates for common patterns so users aren't starting from scratch.
8. **Progressive disclosure**: Simple by default, advanced features available but not overwhelming.
