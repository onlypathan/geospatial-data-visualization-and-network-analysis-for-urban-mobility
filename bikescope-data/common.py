"""Helpers shared by several pipeline steps."""
import json

import numpy as np
import pandas as pd

from config import (EXCLUDE_STATION_NAME_PATTERNS, MIN_TRIP_MIN, OUT, STATION_TABLE, TRIPS_DIR,
                    VIRTUAL_STATION_IDS)


def read_station_table() -> pd.DataFrame:
    """Metro station table -> id, name, region (empty frame if the file is missing)."""
    if not STATION_TABLE.exists():
        print("  no station table found; names will be blank")
        return pd.DataFrame(columns=["id", "name", "region"])
    st = pd.read_csv(STATION_TABLE, encoding_errors="replace")
    st.columns = [c.strip().lower().replace(" ", "_") for c in st.columns]
    id_col = next(c for c in st.columns if c in ("kiosk_id", "station_id", "id"))
    name_col = next((c for c in st.columns if c in ("kiosk_name", "station_name", "name")), None)
    region_col = next((c for c in st.columns if "region" in c), None)
    out = pd.DataFrame({
        "id": pd.to_numeric(st[id_col], errors="coerce"),
        "name": st[name_col] if name_col else "",
        "region": st[region_col] if region_col else "",
    }).dropna(subset=["id"])
    out["id"] = out["id"].astype(int)
    out[["name", "region"]] = out[["name", "region"]].fillna("")
    return out.drop_duplicates("id")


def excluded_station_ids(table: pd.DataFrame) -> dict:
    """Event hubs and temporary docks, matched by name: {id: name}."""
    pat = "|".join(EXCLUDE_STATION_NAME_PATTERNS)
    hit = table[table["name"].astype(str).str.lower().str.contains(pat, regex=True)]
    return dict(zip(hit["id"], hit["name"]))


def load_trips() -> pd.DataFrame:
    """Read every Metro trip CSV in data/raw/trips and return cleaned trips."""
    files = sorted(TRIPS_DIR.glob("*.csv"))
    if not files:
        raise SystemExit(f"No trip CSVs found in {TRIPS_DIR}. Download and unzip Metro quarterly trip files there.")
    frames = []
    for f in files:
        df = pd.read_csv(f, low_memory=False, encoding_errors="replace")
        df.columns = [c.strip().lower() for c in df.columns]
        frames.append(df)
        print(f"  read {f.name}: {len(df):,} rows")
    trips = pd.concat(frames, ignore_index=True)

    for col in ["start_station", "end_station", "duration", "start_lat", "start_lon", "end_lat", "end_lon"]:
        trips[col] = pd.to_numeric(trips[col], errors="coerce")
    trips["start_time"] = pd.to_datetime(trips["start_time"], errors="coerce")

    n0 = len(trips)
    trips = trips.dropna(subset=["start_station", "end_station", "start_time", "duration"])
    trips = trips[trips["duration"] >= MIN_TRIP_MIN]
    trips = trips[~trips["start_station"].isin(VIRTUAL_STATION_IDS) & ~trips["end_station"].isin(VIRTUAL_STATION_IDS)]
    trips = trips[(trips["start_lat"].abs() > 1) & (trips["end_lat"].abs() > 1)]  # drop 0/blank coords
    excluded = excluded_station_ids(read_station_table())
    if excluded:
        hit = trips["start_station"].isin(excluded) | trips["end_station"].isin(excluded)
        print(f"  dropped {int(hit.sum()):,} trips touching {len(excluded)} event/temporary stations: "
              + ", ".join(sorted(map(str, excluded.values()))))
        trips = trips[~hit]
    trips["start_station"] = trips["start_station"].astype(int)
    trips["end_station"] = trips["end_station"].astype(int)
    print(f"  kept {len(trips):,} of {n0:,} trips after cleaning")
    return trips


def write_json(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    with open(path, "w") as f:
        json.dump(obj, f, separators=(",", ":"), default=_json_default)
    print(f"  wrote {path} ({path.stat().st_size / 1e6:.2f} MB)")


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    raise TypeError(type(o))
