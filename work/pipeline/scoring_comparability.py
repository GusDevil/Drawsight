"""Select forecasts comparable to the actual round without hindsight."""

import pandas as pd


def comparable_forecasts(rows):
    required = {"size", "size_used", "scenario"}
    if not required.issubset(rows.columns):
        raise ValueError(f"Forecast scores missing comparison fields: {sorted(required - set(rows.columns))}")
    actual = pd.to_numeric(rows["size"], errors="coerce")
    used = rows["size_used"].astype("string").str.strip()
    numeric = pd.to_numeric(used, errors="coerce")
    same_size = actual.notna() & (actual > 0) & (used.eq("any") | numeric.eq(actual))
    scenario = rows["scenario"].fillna("").astype(str).str.strip()
    return rows[same_size.fillna(False) & scenario.eq("")].copy()


def recent_source_bias(rows, kind, source):
    if rows.empty:
        return None
    selected = rows[(rows["type"] == kind) & (rows["source"] == source) & rows["error"].notna()]
    selected = comparable_forecasts(selected)
    if selected.duplicated(["round", "type"]).any():
        raise ValueError(f"Duplicate {source} forecast for the same round")
    errors = pd.to_numeric(selected["error"], errors="raise").to_numpy()[-6:]
    return float(errors.mean()) if len(errors) >= 3 else None
