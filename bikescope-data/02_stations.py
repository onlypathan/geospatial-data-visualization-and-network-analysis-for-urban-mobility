"""Step 2: build stations.json from trips (+ names from the Metro station table)."""
import pandas as pd

from common import load_trips, read_station_table, write_json


def main():
    trips = load_trips()
    starts = trips[["start_station", "start_lat", "start_lon"]].set_axis(["id", "lat", "lon"], axis=1)
    ends = trips[["end_station", "end_lat", "end_lon"]].set_axis(["id", "lat", "lon"], axis=1)
    coords = pd.concat([starts, ends]).groupby("id")[["lat", "lon"]].median()

    st = coords.join(trips.groupby("start_station").size().rename("trips_out"))
    st = st.join(trips.groupby("end_station").size().rename("trips_in"))
    st = st.fillna(0).reset_index()
    st[["trips_out", "trips_in"]] = st[["trips_out", "trips_in"]].astype(int)

    st = st.merge(read_station_table(), on="id", how="left")
    st[["name", "region"]] = st[["name", "region"]].fillna("")
    st["lat"] = st["lat"].round(6)
    st["lon"] = st["lon"].round(6)
    print(f"  {len(st):,} active stations")
    write_json("stations.json", st[["id", "name", "region", "lat", "lon", "trips_out", "trips_in"]].to_dict("records"))


if __name__ == "__main__":
    main()
