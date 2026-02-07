# PROC Conversion Patterns

## Table of Contents
1. [PROC SQL → pandas/sqlalchemy](#proc-sql)
2. [PROC SORT → sort_values](#proc-sort)
3. [PROC MEANS/SUMMARY → describe/agg](#proc-means)
4. [PROC FREQ → value_counts/crosstab](#proc-freq)
5. [PROC TRANSPOSE → pivot/melt](#proc-transpose)
6. [PROC FORMAT → map/cut/replace](#proc-format)
7. [PROC IMPORT/EXPORT → read_*/to_*](#proc-import)
8. [PROC REG/GLM/LOGISTIC → statsmodels/sklearn](#proc-statistical)
9. [PROC FASTCLUS → sklearn KMeans](#proc-fastclus)
10. [PROC PRINT/REPORT → display/to_string](#proc-print)

---

## 1. PROC SQL {#proc-sql}

PROC SQL is often the easiest to convert because SQL semantics translate well.

**SAS:**
```sas
proc sql;
    create table summary as
    select region,
           count(*) as n_customers,
           sum(revenue) as total_revenue,
           mean(revenue) as avg_revenue
    from customers
    where status = 'ACTIVE'
    group by region
    having count(*) > 10
    order by total_revenue desc;
quit;
```

**Python (pandas):**
```python
summary = (
    customers[customers["status"] == "ACTIVE"]
    .groupby("region")
    .agg(
        n_customers=("revenue", "count"),
        total_revenue=("revenue", "sum"),
        avg_revenue=("revenue", "mean"),
    )
    .reset_index()
)
summary = summary[summary["n_customers"] > 10]
summary = summary.sort_values("total_revenue", ascending=False)
```

**PROC SQL SELECT INTO (macro variable creation):**
```sas
proc sql noprint;
    select count(*) into :n_obs from data;
    select distinct name into :name_list separated by ' ' from data;
quit;
```

**Python:**
```python
n_obs = len(data)
name_list = data["name"].unique().tolist()
# If space-separated string needed: " ".join(data["name"].unique())
```

**PROC SQL subqueries and joins** translate almost directly to pandas merge/query chains. For very complex SQL, consider using `pandasql` or keeping the SQL with `sqlalchemy`:

```python
# Option: keep complex SQL as-is with pandasql
from pandasql import sqldf
result = sqldf("SELECT a.*, b.score FROM table_a a LEFT JOIN table_b b ON a.id = b.id")
```

---

## 2. PROC SORT {#proc-sort}

**SAS:**
```sas
proc sort data=records out=sorted_records nodupkey;
    by id descending date;
run;
```

**Python:**
```python
sorted_records = (
    records
    .sort_values(["id", "date"], ascending=[True, False])
    .drop_duplicates(subset=["id"], keep="first")
)
```

**NODUPKEY keeps first occurrence** of each BY-group key. Use `keep="first"`.
**NODUP** removes exact duplicate rows. Use `drop_duplicates()` with no subset.

---

## 3. PROC MEANS / PROC SUMMARY {#proc-means}

**SAS:**
```sas
proc means data=sales n mean std min max;
    class region product;
    var revenue quantity;
    output out=stats mean=avg_rev avg_qty std=std_rev std_qty;
run;
```

**Python:**
```python
stats = (
    sales.groupby(["region", "product"])[["revenue", "quantity"]]
    .agg(["count", "mean", "std", "min", "max"])
)
# Flatten MultiIndex columns
stats.columns = ["_".join(col).strip() for col in stats.columns]
stats = stats.reset_index()
```

**For output datasets matching SAS _FREQ_ and _TYPE_:**
```python
def proc_means_output(df, class_vars, var_cols, stats=("mean", "std")):
    """Replicate PROC MEANS OUTPUT with _TYPE_ and _FREQ_ columns."""
    from itertools import combinations
    results = []
    for r in range(len(class_vars) + 1):
        for combo in combinations(class_vars, r):
            if combo:
                grouped = df.groupby(list(combo))
            else:
                grouped = df.groupby(lambda x: "Total")
            agg = grouped[var_cols].agg(list(stats))
            agg.columns = ["_".join(c) for c in agg.columns]
            agg["_FREQ_"] = grouped[var_cols[0]].count().values
            agg["_TYPE_"] = sum(2**class_vars.index(v) for v in combo)
            results.append(agg.reset_index())
    return pd.concat(results, ignore_index=True)
```

---

## 4. PROC FREQ {#proc-freq}

**SAS (one-way frequency):**
```sas
proc freq data=survey;
    tables gender / nocum;
run;
```

**Python:**
```python
freq = df["gender"].value_counts().reset_index()
freq.columns = ["gender", "frequency"]
freq["percent"] = (freq["frequency"] / freq["frequency"].sum() * 100).round(2)
```

**SAS (cross-tabulation):**
```sas
proc freq data=survey;
    tables gender * smoking / chisq;
run;
```

**Python:**
```python
# Cross-tab
ct = pd.crosstab(df["gender"], df["smoking"], margins=True)

# Chi-square test
from scipy.stats import chi2_contingency
chi2, p_value, dof, expected = chi2_contingency(
    pd.crosstab(df["gender"], df["smoking"])
)
```

---

## 5. PROC TRANSPOSE {#proc-transpose}

**SAS (long to wide):**
```sas
proc transpose data=long_data out=wide_data prefix=val_;
    by patient_id;
    id visit;
    var measurement;
run;
```

**Python:**
```python
wide_data = long_data.pivot_table(
    index="patient_id",
    columns="visit",
    values="measurement",
    aggfunc="first"  # SAS keeps last by default; use "last" to match
).reset_index()
wide_data.columns = [f"val_{c}" if c != "patient_id" else c for c in wide_data.columns]
```

**SAS (wide to long):**
```sas
proc transpose data=wide_data out=long_data name=variable;
    by patient_id;
    var val_1 val_2 val_3;
run;
```

**Python:**
```python
long_data = wide_data.melt(
    id_vars=["patient_id"],
    value_vars=["val_1", "val_2", "val_3"],
    var_name="_NAME_",
    value_name="COL1"
)
```

---

## 6. PROC FORMAT {#proc-format}

**SAS (value formats):**
```sas
proc format;
    value agefmt
        0-17 = 'Minor'
        18-64 = 'Adult'
        65-high = 'Senior';
    value $statusfmt
        'A' = 'Active'
        'I' = 'Inactive'
        'T' = 'Terminated';
run;
data labeled;
    set raw;
    age_group = put(age, agefmt.);
    status_label = put(status, $statusfmt.);
run;
```

**Python:**
```python
# Numeric ranges → pd.cut
df["age_group"] = pd.cut(
    df["age"],
    bins=[-1, 17, 64, 200],
    labels=["Minor", "Adult", "Senior"]
)

# Character mapping → dict + map
status_map = {"A": "Active", "I": "Inactive", "T": "Terminated"}
df["status_label"] = df["status"].map(status_map)
```

**PROC FORMAT with CNTLIN (format from dataset):**
```python
# Build map from a DataFrame
format_df = pd.read_csv("format_data.csv")
value_map = dict(zip(format_df["start"], format_df["label"]))
df["formatted"] = df["code"].map(value_map)
```

---

## 7. PROC IMPORT / PROC EXPORT {#proc-import}

| SAS | Python |
|-----|--------|
| `proc import datafile='f.csv' dbms=csv` | `pd.read_csv("f.csv")` |
| `proc import datafile='f.xlsx' dbms=xlsx` | `pd.read_excel("f.xlsx")` |
| `proc import datafile='f.txt' dbms=dlm` | `pd.read_csv("f.txt", sep="\t")` |
| `set lib.dataset` (SAS7BDAT) | `pd.read_sas("f.sas7bdat")` |
| `proc export data=df dbms=csv outfile='f.csv'` | `df.to_csv("f.csv", index=False)` |

**Reading SAS7BDAT with encoding:**
```python
df = pd.read_sas("data.sas7bdat", format="sas7bdat", encoding="latin-1")
```

---

## 8. Statistical PROCs {#proc-statistical}

**PROC REG:**
```python
import statsmodels.api as sm
X = sm.add_constant(df[["x1", "x2"]])
model = sm.OLS(df["y"], X).fit()
print(model.summary())
```

**PROC LOGISTIC:**
```python
from sklearn.linear_model import LogisticRegression
# OR for SAS-compatible output:
model = sm.Logit(df["y"], sm.add_constant(df[["x1", "x2"]])).fit()
```

**PROC GLM (ANOVA):**
```python
# CRITICAL: SAS uses Type III SS by default
import statsmodels.api as sm
from statsmodels.formula.api import ols
model = ols("y ~ C(group)", data=df).fit()
anova = sm.stats.anova_lm(model, typ=3)  # typ=3 to match SAS default
```

**⚠️ Common pitfall:** SAS PROC GLM uses Type III Sum of Squares by default. Python statsmodels defaults to Type I. Always specify `typ=3` for SAS-equivalent results.

---

## 9. PROC FASTCLUS {#proc-fastclus}

```python
from sklearn.cluster import KMeans
kmeans = KMeans(n_clusters=5, random_state=42, n_init=10)
df["cluster"] = kmeans.fit_predict(df[feature_cols])
df["distance"] = kmeans.transform(df[feature_cols]).min(axis=1)

# SAS strict=1 equivalent (remove outliers > 1 std from min distance):
threshold = df["distance"].mean() + df["distance"].std()
df_clean = df[df["distance"] <= threshold]
```

---

## 10. PROC PRINT / PROC REPORT {#proc-print}

Generally not converted to code; use `print(df)`, `df.head()`, or `df.to_string()`. For formatted reports, use libraries like `tabulate`, `great_tables`, or export to HTML/Excel.
