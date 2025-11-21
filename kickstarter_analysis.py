# kickstarter_analysis.py
import os
import pandas as pd
import sqlite3             # simple local DB, no extra install needed
from sqlalchemy import create_engine
import matplotlib.pyplot as plt

# ---------- CONFIG ----------
CSV_FILE = "ks-projects-201801.csv"   # change if your file name differs
DB_FILE = "kickstarter.db"
PLOTS_DIR = "plots"
os.makedirs(PLOTS_DIR, exist_ok=True)

# ---------- LOAD CSV ----------
print("Loading CSV...")
df = pd.read_csv(CSV_FILE, low_memory=False)

# Quick peek
print("Rows, cols:", df.shape)
print(df.columns.tolist())

# ---------- SIMPLE CLEANING ----------
# Normalize column names (optional)
df.columns = [c.strip() for c in df.columns]

# Convert common date columns if present (adjust names if different)
for col in ["launched", "deadline"]:
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors="coerce")

# Replace empty strings with NaN
df = df.replace({"": pd.NA})

# Remove obvious bad rows (example: negative goals)
if "goal" in df.columns:
    df = df[df["goal"].notna()]            # keep rows with goal
    df = df[df["goal"] >= 0]               # drop negative goals

# Add small helper columns
if "state" in df.columns:
    df["is_successful"] = (df["state"].str.lower() == "successful")

# ---------- SAVE TO SQLITE (optional) ----------
print("Writing to local sqlite db...")
engine = create_engine(f"sqlite:///{DB_FILE}")
df.to_sql("kickstarter", engine, if_exists="replace", index=False)

# ---------- EXAMPLE ANALYSES & PLOTS ----------

# 1) Success rate by main_category (bar)
print("\nQuery: success rate by main_category")
q = """
SELECT main_category,
       SUM(CASE WHEN lower(state)='successful' THEN 1 ELSE 0 END) AS successful_count,
       COUNT(*) AS total_count
FROM kickstarter
GROUP BY main_category
ORDER BY total_count DESC
"""
cat_stats = pd.read_sql_query(q, engine)
cat_stats["success_rate"] = cat_stats["successful_count"] / cat_stats["total_count"]

# Keep top 20 categories by project count for visualization
top_cats = cat_stats.sort_values("total_count", ascending=False).head(20)
plt.figure(figsize=(10,6))
plt.barh(top_cats["main_category"][::-1], top_cats["success_rate"][::-1])
plt.xlabel("Success rate (fraction)")
plt.title("Success rate by main_category (top 20 by project count)")
plt.tight_layout()
plt.savefig(os.path.join(PLOTS_DIR, "success_rate_by_category.png"), dpi=300)
plt.show()

# 2) Average goal vs average pledged per main_category (grouped bar)
print("Query: avg goal / avg pledged by category")
q2 = """
SELECT main_category,
       AVG(goal) AS avg_goal,
       AVG(pledged) AS avg_pledged
FROM kickstarter
GROUP BY main_category
ORDER BY avg_goal DESC
"""
goal_stats = pd.read_sql_query(q2, engine).dropna().head(20)

# Plot (log scale helps if values vary widely)
x = range(len(goal_stats))
width = 0.35
plt.figure(figsize=(12,6))
plt.bar([i - width/2 for i in x], goal_stats["avg_goal"], width=width)
plt.bar([i + width/2 for i in x], goal_stats["avg_pledged"], width=width)
plt.xticks(x, goal_stats["main_category"], rotation=45, ha="right")
plt.yscale("log")   # optional; remove if you prefer linear scale
plt.ylabel("Average amount (log scale)")
plt.title("Average goal vs average pledged (top 20 categories)")
plt.tight_layout()
plt.savefig(os.path.join(PLOTS_DIR, "avg_goal_vs_pledged.png"), dpi=300)
plt.show()

# 3) Funding trends by year (projects launched and successful)
if "launched" in df.columns:
    print("Computing annual trends...")
    q3 = """
    SELECT strftime('%Y', launched) AS year,
           COUNT(*) AS projects_launched,
           SUM(CASE WHEN lower(state)='successful' THEN 1 ELSE 0 END) AS successful_count
    FROM kickstarter
    WHERE launched IS NOT NULL
    GROUP BY year
    ORDER BY year
    """
    yearly = pd.read_sql_query(q3, engine).dropna()
    yearly["year"] = yearly["year"].astype(int)
    plt.figure(figsize=(10,5))
    plt.plot(yearly["year"], yearly["projects_launched"], marker='o', label="launched")
    plt.plot(yearly["year"], yearly["successful_count"], marker='o', label="successful")
    plt.xlabel("Year")
    plt.ylabel("Count")
    plt.title("Kickstarter projects launched vs successful by year")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "projects_by_year.png"), dpi=300)
    plt.show()
else:
    print("No 'launched' column found; skipping yearly trend.")

# 4) Top projects by backers
if "backers" in df.columns and "name" in df.columns:
    print("Top projects by backers:")
    top_backers = df.sort_values("backers", ascending=False).head(10)[["name","backers","pledged"]]
    print(top_backers.to_string(index=False))
    plt.figure(figsize=(8,5))
    plt.barh(top_backers["name"][::-1], top_backers["backers"][::-1])
    plt.xlabel("Backers")
    plt.title("Top 10 projects by backers")
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "top_projects_by_backers.png"), dpi=300)
    plt.show()

print("Done. Plots saved in", PLOTS_DIR)
