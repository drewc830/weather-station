import sys

import pandas as pd

FIELDS = ["battery_percent", "battery_voltage", "humidity", "pressure_hpa", "rssi", "temperature_f"]
ALIASES = {"temperature": "temperature_f", "pressure": "pressure_hpa"}


def clean(path):
    df = pd.read_csv(path, comment="#", low_memory=False)
    df["_time"] = pd.to_datetime(df["_time"], format="ISO8601", errors="coerce", utc=True)
    df = df.dropna(subset=["_time"])
    if "device" in df and df.device.nunique() > 1:
        raise ValueError("Export one device at a time")
    if "_field" in df:
        df["_value"] = pd.to_numeric(df["_value"], errors="coerce")
        df = df.pivot_table(index="_time", columns="_field", values="_value", aggfunc="first")
    else:
        df = df.set_index("_time")
    for old, new in ALIASES.items():
        if old in df:
            df[new] = df[new].fillna(df[old]) if new in df else df[old]
    missing = set(FIELDS).difference(df.columns)
    if missing:
        raise ValueError(f"Missing fields: {sorted(missing)}")
    result = df[FIELDS].apply(pd.to_numeric, errors="coerce").dropna(how="all")
    if result.empty:
        raise ValueError("No valid measurements")
    result.columns.name = None
    return result.groupby(level=0).first().sort_index()


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "weather-endurance.csv"
    clean(source).to_csv("weather-clean.csv")
