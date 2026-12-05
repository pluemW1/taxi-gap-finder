# Taxi Gap Finder — Where are Bangkok's taxis missing?

2110403 Data Science and Data Engineering (DSDE-CEDT) 2026/1 · Bangkok CCTV Image Analysis

## Setup
```bash
py -3.12 -m venv .venv
.venv\Scripts\activate            # Mac/Linux: source .venv/bin/activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126   # NVIDIA GPU only
pip install -r requirements.txt
$env:PYTHONUTF8=1                 # Windows PowerShell, every new terminal
```
Download `cctv_images.zip` from the course Drive into `data/raw/` (do not unzip).

## Layout
| Folder | Owner | What |
|---|---|---|
| `src/` | Pluem | pipeline stages (ingest, clean, detect, taxi, aggregate, enrich) + Prefect flow |
| `scrape/` | B | OSM, Wikipedia, Traffy, Open-Meteo scrapers |
| `dashboard/` | B | Streamlit app (`streamlit run dashboard/app.py`) |
| `notebooks/`, `reports/` | C | analysis notebook, figures, insights |
| `data/` | — | not in git: raw / bronze / silver / gold |

## Shared data contracts (do not rename)
- `gold/camera_hour.parquet`: camera_id, date, hour, n_frames, cars, taxis, persons
- `gold/camera_features.parquet`: camera_id, name, lat, lon, n_station, n_mall, n_hospital, n_hotel, n_office, n_busstop, n_taxistand, dist_station_m
- `gold/gap_scores.parquet`: camera_id, slot, taxi_rate, demand, gap, rank, insufficient_data

Before real results exist: `python src/make_mock_data.py` (rows have `is_mock = True`).
