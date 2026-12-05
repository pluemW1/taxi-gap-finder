"""Paths and settings shared by every pipeline stage."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
BRONZE = DATA / "bronze"
SILVER = DATA / "silver"
GOLD = DATA / "gold"

ZIP_PATH = RAW / "cctv_images.zip"
INFO_PATH = RAW / "cctv_info.csv"
IMG_DIR = RAW / "images"          # extracted images with ASCII file names
DB_PATH = DATA / "taxi_gap.duckdb"

TZ = "Asia/Bangkok"

for d in (BRONZE, SILVER, GOLD, IMG_DIR):
    d.mkdir(parents=True, exist_ok=True)
