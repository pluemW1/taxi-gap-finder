"""Stage 6 - Lakehouse: load every layer into a DuckLake catalog (DuckDB) with snapshots.

Creates data/lakehouse/  (metadata.ducklake + Parquet data files managed by DuckLake)
  lake.bronze.*  images, cameras
  lake.silver.*  images_clean, coverage, detections, image_counts, car_crops, taxi_crops
  lake.gold.*    camera_hour, camera_features, gap_scores, camera_clusters, gap_zones,
                 quality_hourly, camera_quality, feature_importance, gap_consensus,
                 gap_hourly, city_hourly, best_hours, daily_summary, time_effects, gap_daytype
  lake.gold.v_taxi_hourly      view: taxis / people / vehicles per frame by hour
  lake.meta.load_log           one row per table per run (append-only)

Every run is a new snapshot, so older versions stay queryable (time travel):
  SELECT * FROM lake.gold.gap_scores AT (VERSION => 3);
  SELECT * FROM ducklake_snapshots('lake');
Falls back to a plain DuckDB file (data/taxi_gap.duckdb) if the ducklake extension is unavailable.

Usage:  python src/lakehouse.py          (also runs as a Prefect task in pipeline.py)
"""
from datetime import datetime

import duckdb

from config import BRONZE, DATA, DB_PATH, GOLD, SILVER

LAKE = DATA / "lakehouse"
SOURCES = {
    "bronze": {"images": BRONZE / "images.parquet", "cameras": BRONZE / "cameras.parquet"},
    "silver": {n: SILVER / f"{n}.parquet" for n in
               ["images_clean", "coverage", "detections", "image_counts", "car_crops", "taxi_crops"]},
    "gold": {**{n: GOLD / f"{n}.parquet" for n in
                ["camera_hour", "camera_features", "gap_scores", "quality_hourly", "camera_quality", "gap_hourly"]},
             **{n: GOLD / f"{n}.csv" for n in ["camera_clusters", "gap_zones", "feature_importance", "gap_consensus",
                                               "city_hourly", "best_hours", "daily_summary", "time_effects",
                                               "gap_daytype"]}},
}


def connect():
    """DuckLake catalog if possible (snapshots + time travel), else a plain DuckDB file."""
    con = duckdb.connect()
    try:
        con.execute("INSTALL ducklake; LOAD ducklake;")
        (LAKE / "files").mkdir(parents=True, exist_ok=True)
        con.execute(f"ATTACH 'ducklake:{(LAKE / 'metadata.ducklake').as_posix()}' AS lake "
                    f"(DATA_PATH '{(LAKE / 'files').as_posix()}/')")
        return con, "ducklake"
    except Exception as exc:  # offline / old DuckDB
        print(f"ducklake unavailable ({type(exc).__name__}) -> plain DuckDB file {DB_PATH.name}")
        con.execute(f"ATTACH '{DB_PATH.as_posix()}' AS lake")
        return con, "duckdb"


def q(con, sql):
    return con.execute(sql).fetchdf()


def main():
    con, mode = connect()
    run_at = datetime.now().replace(microsecond=0)
    con.execute("CREATE SCHEMA IF NOT EXISTS lake.meta")
    con.execute("CREATE TABLE IF NOT EXISTS lake.meta.load_log "
                "(run_at TIMESTAMP, layer VARCHAR, table_name VARCHAR, n_rows BIGINT, source VARCHAR)")
    loaded = []
    con.execute("BEGIN TRANSACTION")          # one pipeline run = one snapshot
    for layer, tables in SOURCES.items():
        con.execute(f"CREATE SCHEMA IF NOT EXISTS lake.{layer}")
        for name, path in tables.items():
            if not path.exists():
                continue
            reader = "read_parquet" if path.suffix == ".parquet" else "read_csv_auto"
            con.execute(f"CREATE OR REPLACE TABLE lake.{layer}.{name} AS "
                        f"SELECT * FROM {reader}('{path.as_posix()}')")
            n = con.execute(f"SELECT count(*) FROM lake.{layer}.{name}").fetchone()[0]
            loaded.append((run_at, layer, name, n, path.relative_to(DATA).as_posix()))
    con.executemany("INSERT INTO lake.meta.load_log VALUES (?, ?, ?, ?, ?)", loaded)

    has = {(l, t) for _, l, t, _, _ in loaded}
    if ("gold", "camera_hour") in has:
        con.execute("""
            CREATE OR REPLACE VIEW lake.gold.v_taxi_hourly AS
            SELECT hour,
                   sum(taxis)    / nullif(sum(n_frames_color), 0) AS taxis_per_frame,
                   sum(persons)  / nullif(sum(n_frames), 0)       AS persons_per_frame,
                   sum(vehicles) / nullif(sum(n_frames), 0)       AS vehicles_per_frame
            FROM lake.gold.camera_hour GROUP BY hour ORDER BY hour""")
    con.execute("COMMIT")

    print(f"lakehouse ({mode}): {len(loaded)} tables loaded")
    print(q(con, "SELECT layer, table_name, n_rows FROM lake.meta.load_log "
                 f"WHERE run_at = TIMESTAMP '{run_at}' ORDER BY layer, table_name").to_string(index=False))

    # ---- a few answers straight from SQL (handy for the slides / demo) -------------------
    if ("gold", "camera_hour") in has:
        print("\n-- weekday vs weekend, 07-17 h")
        print(q(con, """SELECT CASE WHEN is_weekend THEN 'weekend' ELSE 'weekday' END AS day_type,
                               round(sum(taxis) / sum(n_frames_color), 3)  AS taxis_per_frame,
                               round(sum(vehicles) / sum(n_frames), 2)     AS vehicles_per_frame,
                               round(sum(persons) / sum(n_frames), 2)      AS persons_per_frame
                        FROM lake.gold.camera_hour WHERE hour BETWEEN 7 AND 17
                        GROUP BY 1 ORDER BY 1""").to_string(index=False))
    if {("gold", "gap_scores"), ("gold", "camera_features")} <= has:
        print("\n-- top 3 taxi gaps per time slot")
        print(q(con, """SELECT g.slot, g.rank, g.camera_id, f.name, round(g.gap, 2) AS gap
                        FROM lake.gold.gap_scores g JOIN lake.gold.camera_features f USING (camera_id)
                        WHERE g.rank <= 3 ORDER BY g.slot DESC, g.rank""").to_string(index=False))
    if mode == "ducklake":
        snaps = q(con, "SELECT snapshot_id, snapshot_time FROM ducklake_snapshots('lake') ORDER BY snapshot_id")
        print(f"\nsnapshots kept: {len(snaps)} (latest {snaps.snapshot_id.iloc[-1]}) -> "
              "time travel: SELECT * FROM lake.gold.gap_scores AT (VERSION => <id>)")
    con.close()


if __name__ == "__main__":
    main()
