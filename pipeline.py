"""End-to-end pipeline, orchestrated with Prefect.

    python pipeline.py                 # run, skipping stages whose output already exists
    python pipeline.py --force         # re-run every stage
    python pipeline.py --with-scrape   # also run B's scrapers (scrape/run_all.py) first
    python pipeline.py --skip-notebooks

Stages (src/*.py, each can also be run on its own):
  ingest -> clean -> detect (YOLO) -> make_crops -> taxi (CLIP + LR) -> aggregate -> enrich
  -> notebooks (traffic_patterns -> analysis -> time_patterns -> spatial_hotspots) -> lakehouse (DuckLake) -> visualize
Web scraping is a separate module (scrape/) as the course requires; enrich only reads its output.
"""
import argparse
import importlib
import subprocess
import sys
from pathlib import Path

from prefect import flow, get_run_logger, task

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from config import BRONZE, DATA, GOLD, RAW, SILVER  # noqa: E402

# stage -> output that proves it already ran (None = cheap, always run)
OUTPUTS = {
    "ingest": BRONZE / "images.parquet",
    "clean": SILVER / "images_clean.parquet",
    "detect": SILVER / "image_counts.parquet",
    "make_crops": SILVER / "car_crops.parquet",
    "taxi": SILVER / "taxi_crops.parquet",
    "aggregate": None,
    "enrich": None,
    "lakehouse": None,
    "visualize": None,
}


def run_stage(name: str, force: bool, *args: str):
    log = get_run_logger()
    out = OUTPUTS[name]
    if out is not None and out.exists() and not force:
        log.info(f"skip {name}: {out.relative_to(ROOT)} exists")
        return str(out)
    log.info(f"run {name} {' '.join(args)}")
    module = importlib.import_module(name)
    old_argv, sys.argv = sys.argv, [f"{name}.py", *args]   # each stage parses its own argv
    try:
        module.main()
    finally:
        sys.argv = old_argv
    return str(out) if out else name


@task(retries=2, retry_delay_seconds=30)
def scrape():
    script = ROOT / "scrape" / "run_all.py"
    if not script.exists():
        get_run_logger().warning("scrape/run_all.py not found - skipping scraping")
        return
    subprocess.run([sys.executable, str(script)], check=True, cwd=ROOT)


@task
def ingest(force):
    return run_stage("ingest", force)


@task
def clean(force):
    return run_stage("clean", force)


@task
def detect(force):
    return run_stage("detect", force)


@task
def make_crops(force):
    return run_stage("make_crops", force)


@task
def taxi(force):
    if not list((DATA / "label").glob("labels_set*.csv")):
        raise RuntimeError("no labels yet - run `streamlit run src/label_app.py` first")
    return run_stage("taxi", force)


@task
def aggregate(force):
    return run_stage("aggregate", force)


@task
def enrich(force):
    if not (RAW / "osm_poi.csv").exists():
        get_run_logger().warning("data/raw/osm_poi.csv missing - run scrape/osm.py; skipping enrich")
        return None
    return run_stage("enrich", force)


NOTEBOOKS = ["traffic_patterns", "analysis", "time_patterns", "spatial_hotspots"]   # order matters


@task(retries=1)
def run_notebook(name: str):
    path = ROOT / "notebooks" / f"{name}.ipynb"
    if not path.exists():
        get_run_logger().warning(f"{path.name} not found - skipped")
        return
    subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute",
                    "--inplace", "--ExecutePreprocessor.timeout=900", str(path)], check=True, cwd=path.parent)
    return name


@task
def lakehouse(force):
    return run_stage("lakehouse", force)


@task
def visualize(force):
    return run_stage("visualize", force)


@flow(name="taxi-gap-finder", log_prints=True)
def pipeline(force: bool = False, with_scrape: bool = False, notebooks: bool = True):
    if with_scrape:
        scrape()
    ingest(force)
    clean(force)
    detect(force)
    make_crops(force)
    taxi(force)
    aggregate(force)
    enrich(force)
    if notebooks:
        for name in NOTEBOOKS:
            run_notebook(name)
    lakehouse(force)
    visualize(force)
    print(f"done - gold tables in {GOLD.relative_to(ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--with-scrape", action="store_true")
    ap.add_argument("--skip-notebooks", action="store_true")
    a = ap.parse_args()
    pipeline(force=a.force, with_scrape=a.with_scrape, notebooks=not a.skip_notebooks)
