"""Step 4: trip flows for the primary challenge.

Outputs (data/out/):
  flows_by_hour.json  - top routes per hour, weekday vs weekend, as average trips per day
  rides_by_hour.json  - average rides per hour, weekday vs weekend (line chart)
  top_routes.csv      - top 10 routes overall (paper table)
"""
import pandas as pd

from common import load_trips, write_json
from config import OUT, TOP_FLOWS_PER_HOUR


def main():
    trips = load_trips()
    trips["hour"] = trips["start_time"].dt.hour
    trips["date"] = trips["start_time"].dt.date
    trips["day_type"] = (trips["start_time"].dt.dayofweek >= 5).map({False: "weekday", True: "weekend"})
    days = trips.groupby("day_type")["date"].nunique()
    print(f"  period: {trips.date.min()} to {trips.date.max()} ({days.get('weekday', 0)} weekdays, {days.get('weekend', 0)} weekend days)")

    # Line chart: average rides per hour
    rides = trips.groupby(["day_type", "hour"]).size().rename("trips").reset_index()
    rides["avg_trips"] = (rides["trips"] / rides["day_type"].map(days)).round(2)
    wide = rides.pivot(index="hour", columns="day_type", values="avg_trips").reindex(range(24)).fillna(0)
    write_json("rides_by_hour.json", [
        {"hour": int(h), "weekday": float(r.get("weekday", 0)), "weekend": float(r.get("weekend", 0))}
        for h, r in wide.iterrows()
    ])

    # Flow map: station-to-station routes (round trips can't be drawn as arcs)
    od = trips[trips.start_station != trips.end_station]
    flows = od.groupby(["day_type", "hour", "start_station", "end_station"]).size().rename("trips").reset_index()
    flows["avg_trips"] = (flows["trips"] / flows["day_type"].map(days)).round(3)
    flows = (flows.sort_values("trips", ascending=False)
                  .groupby(["day_type", "hour"]).head(TOP_FLOWS_PER_HOUR)
                  .sort_values(["day_type", "hour", "trips"], ascending=[True, True, False]))
    write_json("flows_by_hour.json", [
        {"o": int(r.start_station), "d": int(r.end_station), "hour": int(r.hour),
         "day_type": r.day_type, "trips": int(r.trips), "avg_trips": float(r.avg_trips)}
        for r in flows.itertuples()
    ])

    # Paper table: top 10 routes overall
    names = pd.read_json(OUT / "stations.json").set_index("id")["name"] if (OUT / "stations.json").exists() else pd.Series(dtype=str)
    top = od.groupby(["start_station", "end_station"]).size().rename("trips").nlargest(10).reset_index()
    top["from"] = top.start_station.map(names).fillna(top.start_station.astype(str))
    top["to"] = top.end_station.map(names).fillna(top.end_station.astype(str))
    top["share_of_trips_pct"] = (100 * top.trips / len(trips)).round(2)
    top[["from", "to", "trips", "share_of_trips_pct"]].to_csv(OUT / "top_routes.csv", index=False)
    print(f"  wrote {OUT / 'top_routes.csv'}")
    print(top[["from", "to", "trips"]].to_string(index=False))


if __name__ == "__main__":
    main()
