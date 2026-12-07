"""Step 1: download LA County block groups and ACS income/population."""
import io
import json
import zipfile

import geopandas as gpd
import pandas as pd
import requests

from config import ACS_YEAR, BG_URLS, CENSUS_API_KEY, COUNTY_FIPS, RAW, STATE_FIPS


def download_blockgroups():
    for url in BG_URLS:
        try:
            print(f"Downloading {url}")
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            break
        except Exception as e:  # try the next source
            print(f"  failed: {e}")
    else:
        raise SystemExit("Could not download block groups. Download one of BG_URLS manually into data/raw/bg_shp/.")

    shp_dir = RAW / "bg_shp"
    zipfile.ZipFile(io.BytesIO(r.content)).extractall(shp_dir)
    gdf = gpd.read_file(next(shp_dir.glob("*.shp")))
    gdf = gdf[gdf["COUNTYFP"] == COUNTY_FIPS][["GEOID", "geometry"]].to_crs("EPSG:4326")
    gdf.to_file(RAW / "blockgroups_la.gpkg", driver="GPKG")
    print(f"  saved {len(gdf):,} LA County block groups")


def census_get(params, year):
    """Call the Census API; on a non-JSON reply, show what the server actually said."""
    url = f"https://api.census.gov/data/{year}/acs/acs5"
    if CENSUS_API_KEY:
        params = params + [("key", CENSUS_API_KEY)]
    r = requests.get(url, params=params, timeout=120)
    try:
        rows = r.json()
    except ValueError:
        raise RuntimeError(f"HTTP {r.status_code} from {r.url}\n  server said: {r.text[:300].strip()!r}")
    return pd.DataFrame(rows[1:], columns=rows[0])


# The API accepts the block-group hierarchy in two spellings; try both.
BG_QUERIES = [
    [("in", f"state:{STATE_FIPS}"), ("in", f"county:{COUNTY_FIPS}"), ("in", "tract:*")],
    [("in", f"state:{STATE_FIPS} county:{COUNTY_FIPS} tract:*")],
]


def download_acs():
    errors = []
    for year in (ACS_YEAR, ACS_YEAR - 1):  # fall back one year if the newest release isn't served
        for geo in BG_QUERIES:
            try:
                print(f"Downloading ACS {year} 5-year income + population by block group")
                df = census_get([("get", "B19013_001E,B01003_001E"), ("for", "block group:*")] + geo, year)
                county = census_get([("get", "B19013_001E"), ("for", f"county:{COUNTY_FIPS}"),
                                     ("in", f"state:{STATE_FIPS}")], year)
                break
            except Exception as e:
                errors.append(str(e))
                print(f"  failed: {e}")
        else:
            continue
        break
    else:
        raise SystemExit(
            "Census API did not return data. If the message above mentions a key or a limit, get a free key at "
            "https://api.census.gov/data/key_signup.html and run:  export CENSUS_API_KEY=yourkey")

    df["GEOID"] = df["state"] + df["county"] + df["tract"] + df["block group"]
    df["income"] = pd.to_numeric(df["B19013_001E"], errors="coerce")
    df.loc[df["income"] < 0, "income"] = None  # Census uses -666666666 for "not available"
    df["pop"] = pd.to_numeric(df["B01003_001E"], errors="coerce").fillna(0).astype(int)
    df[["GEOID", "income", "pop"]].to_csv(RAW / "acs_bg.csv", index=False)
    print(f"  saved {len(df):,} rows (ACS {year}); {df['income'].isna().sum():,} block groups have no income estimate")

    median = float(county["B19013_001E"].iloc[0])
    with open(RAW / "acs_county.json", "w") as f:
        json.dump({"county_median_income": median, "acs_year": year}, f)
    print(f"  LA County median household income: ${median:,.0f}")


if __name__ == "__main__":
    import sys
    RAW.mkdir(parents=True, exist_ok=True)
    if "--acs-only" not in sys.argv:
        download_blockgroups()
    download_acs()
