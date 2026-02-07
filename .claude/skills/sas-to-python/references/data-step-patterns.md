# DATA Step Conversion Patterns

## Table of Contents
1. [Basic DATA Step → DataFrame Operations](#basic)
2. [RETAIN + BY Group → groupby/transform](#retain)
3. [FIRST./LAST. Processing](#first-last)
4. [Arrays → vectorized operations](#arrays)
5. [OUTPUT Statement → DataFrame construction](#output)
6. [SET/MERGE → concat/merge](#set-merge)
7. [Conditional Logic (IF/THEN/ELSE)](#conditional)
8. [DO Loops → apply/vectorize](#do-loops)
9. [Missing Value Handling](#missing-values)
10. [Date Processing](#dates)

---

## 1. Basic DATA Step → DataFrame Operations {#basic}

**SAS:**
```sas
data work.output;
    set work.input;
    total_bill = total_bill - 2;
    new_bill = total_bill / 2;
    where age > 30;
    keep name age total_bill new_bill;
run;
```

**Python:**
```python
df = input_df.copy()
df["total_bill"] = df["total_bill"] - 2
df["new_bill"] = df["total_bill"] / 2
df = df.loc[df["age"] > 30, ["name", "age", "total_bill", "new_bill"]]
```

**Key differences:**
- SAS processes row-by-row implicitly; pandas operates on entire columns (vectorized)
- SAS `WHERE` filters before processing; pandas `loc`/`query` after assignment (use order carefully)
- SAS `KEEP`/`DROP` → pandas column selection or `.drop(columns=[...])`

---

## 2. RETAIN + BY Group Processing {#retain}

RETAIN is one of the trickiest SAS concepts to convert. It persists variable values across rows.

**SAS (cumulative sum by group):**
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

**Python (idiomatic):**
```python
df = df.sort_values("region")
df["cum_amount"] = df.groupby("region")["amount"].cumsum()
```

**SAS (complex retain with conditional logic):**
```sas
data flagged;
    set sorted_data;
    by patient_id visit_date;
    retain prev_status high_risk_flag;
    if first.patient_id then do;
        prev_status = status;
        high_risk_flag = 0;
    end;
    if status = 'CRITICAL' and prev_status ^= 'CRITICAL' then
        high_risk_flag = 1;
    prev_status = status;
run;
```

**Python (when simple groupby won't do):**
```python
def apply_retain_logic(group: pd.DataFrame) -> pd.DataFrame:
    """Replicate complex RETAIN logic within each group."""
    group = group.sort_values("visit_date").copy()
    prev_status = None
    high_risk_flags = []
    for _, row in group.iterrows():
        if prev_status is None:
            flag = 0
        elif row["status"] == "CRITICAL" and prev_status != "CRITICAL":
            flag = 1
        else:
            flag = high_risk_flags[-1] if high_risk_flags else 0
        high_risk_flags.append(flag)
        prev_status = row["status"]
    group["high_risk_flag"] = high_risk_flags
    return group

df = df.groupby("patient_id", group_keys=False).apply(apply_retain_logic)
```

**Decision guide for RETAIN conversion:**
- Simple cumulative sum/count → `groupby().cumsum()` or `groupby().cumcount()`
- Running min/max → `groupby().cummin()` / `groupby().cummax()`
- Lag-based logic → `groupby().shift()`
- Complex stateful logic → `groupby().apply()` with explicit row iteration
- Global retain (no BY group) → `iterrows()` or `cumsum()`/`expanding()`

---

## 3. FIRST./LAST. Processing {#first-last}

**SAS:**
```sas
proc sort data=records; by id date; run;
data deduped;
    set records;
    by id;
    if first.id then output;
run;
```

**Python:**
```python
df = df.sort_values(["id", "date"])
deduped = df.groupby("id", as_index=False).first()
# OR: df.drop_duplicates(subset=["id"], keep="first")
```

**SAS (split by first/last):**
```sas
data unique duplicates;
    set records;
    by id;
    if first.id and last.id then output unique;
    else output duplicates;
run;
```

**Python:**
```python
counts = df.groupby("id")["id"].transform("count")
unique = df[counts == 1]
duplicates = df[counts > 1]
```

**SAS (sum within group, output at last):**
```sas
data totals;
    set sales;
    by region;
    retain total 0;
    total + amount;
    if last.region then do;
        output;
        total = 0;
    end;
run;
```

**Python:**
```python
totals = df.groupby("region", as_index=False)["amount"].sum()
totals.columns = ["region", "total"]
```

---

## 4. SAS Arrays → Vectorized Operations {#arrays}

**SAS:**
```sas
data scored;
    set raw_data;
    array scores{5} q1-q5;
    array flags{5} flag1-flag5;
    do i = 1 to 5;
        if scores{i} >= 80 then flags{i} = 1;
        else flags{i} = 0;
    end;
    total = sum(of q1-q5);
    drop i;
run;
```

**Python:**
```python
score_cols = [f"q{i}" for i in range(1, 6)]
flag_cols = [f"flag{i}" for i in range(1, 6)]
for sc, fc in zip(score_cols, flag_cols):
    df[fc] = (df[sc] >= 80).astype(int)
df["total"] = df[score_cols].sum(axis=1)

# Or fully vectorized with numpy:
import numpy as np
score_data = df[score_cols].values
df[flag_cols] = (score_data >= 80).astype(int)
df["total"] = score_data.sum(axis=1)
```

---

## 5. OUTPUT Statement Patterns {#output}

**SAS (multiple outputs per input row):**
```sas
data expanded;
    set contracts;
    do month = start_month to end_month;
        output;
    end;
run;
```

**Python:**
```python
rows = []
for _, row in contracts.iterrows():
    for month in range(row["start_month"], row["end_month"] + 1):
        new_row = row.to_dict()
        new_row["month"] = month
        rows.append(new_row)
expanded = pd.DataFrame(rows)

# OR more efficient with explode:
contracts["month"] = contracts.apply(
    lambda r: list(range(r["start_month"], r["end_month"] + 1)), axis=1
)
expanded = contracts.explode("month")
```

---

## 6. SET/MERGE → concat/merge {#set-merge}

**SAS SET (vertical stack):**
```sas
data combined;
    set data1 data2 data3;
run;
```
**Python:** `combined = pd.concat([data1, data2, data3], ignore_index=True)`

**SAS MERGE (horizontal join):**
```sas
proc sort data=a; by id; run;
proc sort data=b; by id; run;
data merged;
    merge a(in=ina) b(in=inb);
    by id;
    if ina and inb;  /* inner join */
run;
```
**Python:** `merged = pd.merge(a, b, on="id", how="inner")`

**SAS MERGE in= patterns:**
- `if ina and inb` → `how="inner"`
- `if ina` → `how="left"`
- `if inb` → `how="right"`
- No condition → `how="outer"`

---

## 7. Conditional Logic {#conditional}

**SAS:**
```sas
data binned;
    set data;
    length risk_category $10;
    if score < 30 then risk_category = 'Low';
    else if score < 70 then risk_category = 'Medium';
    else risk_category = 'High';
run;
```

**Python:**
```python
conditions = [df["score"] < 30, df["score"] < 70]
choices = ["Low", "Medium"]
df["risk_category"] = np.select(conditions, choices, default="High")

# OR with pd.cut for numeric binning:
df["risk_category"] = pd.cut(
    df["score"], bins=[-np.inf, 30, 70, np.inf],
    labels=["Low", "Medium", "High"]
)
```

---

## 8. DO Loops {#do-loops}

**SAS DO UNTIL (investment growth):**
```sas
data invest;
    retain value 0 year 0;
    do i = 1 to 30 until (value >= 50000);
        value = value + 1200;
        value = value + value * 0.05;
        year + 1;
        output;
    end;
    drop i;
run;
```

**Python:**
```python
rows = []
value = 0
for year in range(1, 31):
    value += 1200
    value += value * 0.05
    rows.append({"value": value, "year": year})
    if value >= 50000:
        break
invest = pd.DataFrame(rows)
```

---

## 9. Missing Value Handling {#missing-values}

**Critical difference:** SAS uses `.` for numeric missing and `''` for character missing. Python/pandas uses `NaN`/`None`/`pd.NA`.

**SAS missing value behavior in arithmetic:**
- `3 + . = .` → Python: `3 + np.nan = nan` ✓ (same)
- `sum(3, .)= 3` (SAS `SUM()` ignores missing) → Python: `np.nansum([3, np.nan])` or `pd.Series([3, np.nan]).sum()`
- `3 + .` in comparison: SAS treats `.` as negative infinity → Python does NOT

**SAS missing value sort order:** Missing values sort FIRST (smallest). Pandas: `NaN` sorts LAST by default. Use `na_position="first"` to match SAS behavior.

```python
df.sort_values("col", na_position="first")  # match SAS sort order
```

**COALESCE equivalent:**
```python
# SAS: coalesce(a, b, c)
df["result"] = df["a"].fillna(df["b"]).fillna(df["c"])
# OR: df[["a","b","c"]].bfill(axis=1).iloc[:, 0]
```

---

## 10. Date Processing {#dates}

**Critical:** SAS dates are days since Jan 1, 1960. SAS datetimes are seconds since Jan 1, 1960.

**SAS:**
```sas
data dates;
    sas_date = '01JAN2020'd;
    year_val = year(sas_date);
    month_val = month(sas_date);
    age_days = today() - birth_date;
    next_month = intnx('month', sas_date, 1, 'beginning');
run;
```

**Python:**
```python
from datetime import datetime
import pandas as pd

sas_date = pd.Timestamp("2020-01-01")
year_val = sas_date.year
month_val = sas_date.month
age_days = (pd.Timestamp.today() - birth_date).days
next_month = sas_date + pd.offsets.MonthBegin(1)

# Converting SAS numeric date to Python:
def sas_date_to_python(sas_numeric_date: float) -> pd.Timestamp:
    """Convert SAS numeric date (days since 1960-01-01) to pandas Timestamp."""
    SAS_EPOCH = pd.Timestamp("1960-01-01")
    if pd.isna(sas_numeric_date):
        return pd.NaT
    return SAS_EPOCH + pd.Timedelta(days=int(sas_numeric_date))
```

**INTNX/INTCK equivalents:**
```python
# SAS: intck('month', date1, date2) → months between
months_between = (date2.year - date1.year) * 12 + (date2.month - date1.month)

# SAS: intnx('month', date, 3, 'beginning') → 3 months forward, start of month
result = date + pd.offsets.MonthBegin(3)

# SAS: intnx('year', date, 1, 'end') → 1 year forward, end of year
result = date + pd.offsets.YearEnd(1)
```
