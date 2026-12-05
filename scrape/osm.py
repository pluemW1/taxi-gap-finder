"""Download Bangkok POIs with a single bbox query."""
from common import fetch, as_json, output
from collections import Counter

ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
FILTERS = [
    ('["railway"="station"]', "railway", {"station"}, "station"),
    ('["shop"~"^(mall|department_store)$"]', "shop", {"mall", "department_store"}, "mall"),
    ('["amenity"="hospital"]', "amenity", {"hospital"}, "hospital"),
    ('["tourism"="hotel"]', "tourism", {"hotel"}, "hotel"),
    ('["office"]', "office", None, "office"),
    ('["highway"="bus_stop"]', "highway", {"bus_stop"}, "bus_stop"),
    ('["amenity"="taxi"]', "amenity", {"taxi"}, "taxi_stand"),
]
QUERY = ('[out:json][timeout:110][bbox:13.69,100.38,13.83,100.64];('
         + ''.join('nwr' + f[0] + ';' for f in FILTERS) + ');out tags center;')


def decode(raw):
    data = as_json(raw)
    if data.get("remark") or not data.get("elements"):
        raise ValueError(data.get("remark", "Missing Overpass elements"))
    rows = []
    for place in data["elements"]:
        tags = place["tags"]
        point = place.get("center", place)
        for _, key, choices, category in FILTERS:
            if key in tags and (choices is None or tags[key] in choices):
                rows.append(dict(osm_id=place["id"], osm_type=place["type"], category=category,
                                 name=tags.get("name") or tags.get("name:en", ""),
                                 lat=point["lat"], lon=point["lon"]))
    return rows


def main():
    rows = fetch("osm_bbox_v1.json", ENDPOINTS, decode, params={"data": QUERY}, timeout=130)
    output("osm_poi.csv", "osm_id osm_type category name lat lon".split(), rows)
    print(dict(Counter(r["category"] for r in rows)))


if __name__ == "__main__":
    main()
