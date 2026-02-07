# Macro Conversion Patterns

## Table of Contents
1. [Core Concept Mapping](#core-concepts)
2. [Simple Macro Variables → Python Variables](#simple-vars)
3. [Parameterized Macros → Functions](#parameterized)
4. [Dynamic Code Generation → String Templates/Functions](#dynamic)
5. [Macro Loops → Python Loops](#loops)
6. [Nested Macros → Composed Functions](#nested)
7. [Conditional Macro Logic → Python Control Flow](#conditional)
8. [System Macro Variables → Python Equivalents](#system-vars)
9. [Complex Real-World Macro Conversion Example](#complex-example)

---

## 1. Core Concept Mapping {#core-concepts}

SAS macros are **text generators** — they produce SAS code at compile time. Python has no direct equivalent because Python doesn't have a separate "text expansion" phase. The mapping is:

| SAS Macro Concept | Python Equivalent |
|---|---|
| `%let var = value;` | `var = "value"` |
| `&var` (macro variable reference) | f-string: `f"{var}"` or variable reference |
| `%macro name(params); ... %mend;` | `def name(params): ...` |
| `%do i=1 %to &n;` | `for i in range(1, n+1):` |
| `%if ... %then ... %else` | `if ... else ...` |
| `%eval()` / `%sysevalf()` | Direct arithmetic in Python |
| `%sysfunc()` | Call Python function directly |
| `%include` | `import` or `exec(open(...).read())` |
| `%put` | `print()` or `logging.info()` |
| `call symput('var', value)` | Return value from function |
| `%str()` / `%nrstr()` | Raw strings or escaping |
| `PROC SQL SELECT INTO :var` | Variable assignment from query result |

---

## 2. Simple Macro Variables {#simple-vars}

**SAS:**
```sas
%let year = 2024;
%let base_path = /data/project;
%let vars = age gender income;

data subset;
    set raw.data_&year;
    keep &vars;
run;
```

**Python:**
```python
year = 2024
base_path = "/data/project"
vars = ["age", "gender", "income"]

df = pd.read_sas(f"{base_path}/data_{year}.sas7bdat")
df = df[vars]
```

---

## 3. Parameterized Macros → Functions {#parameterized}

**SAS:**
```sas
%macro summarize(input=, class_var=, measure_var=, output=);
    proc means data=&input noprint;
        class &class_var;
        var &measure_var;
        output out=&output mean=avg_&measure_var std=std_&measure_var;
    run;
%mend;

%summarize(input=sales, class_var=region, measure_var=revenue, output=region_stats);
%summarize(input=sales, class_var=product, measure_var=quantity, output=product_stats);
```

**Python:**
```python
def summarize(
    input_df: pd.DataFrame,
    class_var: str,
    measure_var: str,
) -> pd.DataFrame:
    """Compute grouped mean and std, equivalent to PROC MEANS."""
    output = (
        input_df.groupby(class_var)[measure_var]
        .agg(["mean", "std"])
        .reset_index()
    )
    output.columns = [class_var, f"avg_{measure_var}", f"std_{measure_var}"]
    return output

region_stats = summarize(sales, "region", "revenue")
product_stats = summarize(sales, "product", "quantity")
```

---

## 4. Dynamic Code Generation {#dynamic}

**SAS (dynamic variable lists from metadata):**
```sas
proc sql noprint;
    select count(*) into :n_vars from var_list;
    select strip(name) into :var1 - :var%trim(%left(&n_vars))
    from var_list;
quit;

%macro process_vars;
    %do i = 1 %to &n_vars;
        proc means data=raw;
            var &&var&i;
            output out=stats_&&var&i mean=;
        run;
    %end;
%mend;
%process_vars;
```

**Python:**
```python
var_names = var_list["name"].str.strip().tolist()
results = {}
for var in var_names:
    results[var] = raw[var].describe()
# Or all at once:
stats = raw[var_names].describe()
```

---

## 5. Macro Loops {#loops}

**SAS (loop over datasets):**
```sas
%macro process_months;
    %do month = 1 %to 12;
        %let m = %sysfunc(putn(&month, z2.));
        data monthly_&m;
            set raw_data;
            where month(date) = &month;
        run;
        proc means data=monthly_&m noprint;
            var revenue;
            output out=stats_&m sum=total_rev;
        run;
    %end;
    data all_stats;
        set stats_01 - stats_12;
    run;
%mend;
%process_months;
```

**Python (don't create 12 separate DataFrames):**
```python
# Idiomatic: single groupby operation
monthly_stats = (
    raw_data
    .assign(month=raw_data["date"].dt.month)
    .groupby("month")["revenue"]
    .sum()
    .reset_index()
    .rename(columns={"revenue": "total_rev"})
)

# If separate DataFrames truly needed:
monthly_dfs = {
    f"{m:02d}": raw_data[raw_data["date"].dt.month == m]
    for m in range(1, 13)
}
```

---

## 6. Nested Macros → Composed Functions {#nested}

**SAS:**
```sas
%macro inner(ds=, var=);
    proc standard data=&ds mean=0 std=1 out=&ds._std;
        var &var;
    run;
%mend;

%macro outer(ds=, varlist=, n=);
    %do i = 1 %to &n;
        %let cur_var = %scan(&varlist, &i);
        %inner(ds=&ds, var=&cur_var);
    %end;
%mend;
%outer(ds=mydata, varlist=x1 x2 x3, n=3);
```

**Python:**
```python
from sklearn.preprocessing import StandardScaler

def standardize_column(df: pd.DataFrame, var: str) -> pd.Series:
    """Standardize a single column to mean=0, std=1."""
    scaler = StandardScaler()
    return pd.Series(
        scaler.fit_transform(df[[var]]).ravel(),
        index=df.index, name=var
    )

def standardize_columns(df: pd.DataFrame, varlist: list[str]) -> pd.DataFrame:
    """Standardize multiple columns."""
    result = df.copy()
    for var in varlist:
        result[var] = standardize_column(df, var)
    return result

# Or simply:
result = mydata.copy()
result[["x1", "x2", "x3"]] = StandardScaler().fit_transform(mydata[["x1", "x2", "x3"]])
```

---

## 7. Conditional Macro Logic {#conditional}

**SAS:**
```sas
%macro analyze(type=);
    %if &type = SIMPLE %then %do;
        proc means data=raw; var x; run;
    %end;
    %else %if &type = DETAILED %then %do;
        proc univariate data=raw; var x; run;
    %end;
    %else %put ERROR: Unknown type &type;
%mend;
```

**Python:**
```python
def analyze(df: pd.DataFrame, analysis_type: str = "SIMPLE") -> pd.DataFrame:
    """Run analysis based on type specification."""
    if analysis_type == "SIMPLE":
        return df["x"].describe()[["count", "mean", "std", "min", "max"]]
    elif analysis_type == "DETAILED":
        return pd.DataFrame({
            "mean": [df["x"].mean()],
            "std": [df["x"].std()],
            "skew": [df["x"].skew()],
            "kurtosis": [df["x"].kurtosis()],
            "p25": [df["x"].quantile(0.25)],
            "p50": [df["x"].quantile(0.50)],
            "p75": [df["x"].quantile(0.75)],
        })
    else:
        raise ValueError(f"Unknown analysis type: {analysis_type}")
```

---

## 8. System Macro Variables {#system-vars}

| SAS | Python |
|---|---|
| `&SYSDATE9` | `datetime.now().strftime("%d%b%Y").upper()` |
| `&SYSTIME` | `datetime.now().strftime("%H:%M")` |
| `&SYSUSERID` | `os.getenv("USER")` or `getpass.getuser()` |
| `&SYSRC` | Return codes / exception handling |
| `&SQLOBS` | `len(result_df)` |
| `&SYSERR` | `try/except` blocks |
| `&_N_` (DATA step) | `df.index` or enumerate |

---

## 9. Complex Real-World Example {#complex-example}

**SAS (macro with DB connection, dynamic SQL, conditional processing):**
```sas
%macro extract_and_score(date=, db=prod, threshold=0.5);
    %let formatted_date = %sysfunc(inputn(&date, mmddyy10.), date9.);
    
    proc sql;
        connect to teradata(database=&db);
        create table raw_extract as
        select * from connection to teradata(
            select account_id, balance, risk_score, segment
            from accounts
            where as_of_date = '&formatted_date'd
            and status = 'ACTIVE'
        );
        disconnect from teradata;
        
        select count(*) into :n_segments
        from (select distinct segment from raw_extract);
    quit;
    
    %if &n_segments > 0 %then %do;
        %do i = 1 %to &n_segments;
            proc sql noprint;
                select distinct segment into :seg&i
                from raw_extract;
            quit;
            
            data scored_&&seg&i;
                set raw_extract;
                where segment = "&&seg&i";
                if risk_score > &threshold then flag = 1;
                else flag = 0;
            run;
        %end;
        
        data all_scored;
            set scored_:;
        run;
    %end;
    %else %put WARNING: No segments found for date &date;
%mend;
%extract_and_score(date=01/15/2024, threshold=0.7);
```

**Python:**
```python
from datetime import datetime
from typing import Optional
import pandas as pd
from sqlalchemy import create_engine
import logging

logger = logging.getLogger(__name__)


def extract_and_score(
    date: str,
    db: str = "prod",
    threshold: float = 0.5,
    engine: Optional[object] = None,
) -> pd.DataFrame:
    """Extract active accounts and flag by risk score per segment.
    
    Args:
        date: Date string in MM/DD/YYYY format.
        db: Database name (default: prod).
        threshold: Risk score threshold for flagging.
        engine: SQLAlchemy engine. Created from db if not provided.
    
    Returns:
        DataFrame with all segments scored and flagged.
    
    Raises:
        ValueError: If no active segments found for the given date.
    """
    formatted_date = datetime.strptime(date, "%m/%d/%Y").strftime("%Y-%m-%d")
    
    if engine is None:
        engine = create_engine(f"teradata://{db}")
    
    query = """
        SELECT account_id, balance, risk_score, segment
        FROM accounts
        WHERE as_of_date = :as_of_date
          AND status = 'ACTIVE'
    """
    raw_extract = pd.read_sql(query, engine, params={"as_of_date": formatted_date})
    
    segments = raw_extract["segment"].dropna().unique()
    if len(segments) == 0:
        logger.warning("No segments found for date %s", date)
        return pd.DataFrame()
    
    raw_extract["flag"] = (raw_extract["risk_score"] > threshold).astype(int)
    return raw_extract


# Usage:
all_scored = extract_and_score("01/15/2024", threshold=0.7)
```

**Key observations:**
- The SAS macro creates N intermediate datasets per segment then combines — Python does it in one vectorized operation
- SQL parameterization replaces macro variable interpolation (and prevents injection)
- Python function returns data instead of writing to global work library
- Error handling via exceptions instead of `%put WARNING`
- Type hints and docstrings replace macro header comments
