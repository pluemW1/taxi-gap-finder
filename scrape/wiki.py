from urllib.parse import urljoin

from bs4 import BeautifulSoup

from common import fetch, output

URL = "https://en.wikipedia.org/wiki/List_of_rapid_transit_stations_in_Bangkok"


def cell_text(cell):
    value = cell.get_text(" ", strip=True)
    image = cell.find("img")
    if image and not value:
        return urljoin(URL, image.get("src", ""))
    # The visible line badge may say only "BTS" while its link identifies the line.
    titles = [a["title"] for a in cell.select("a[title]") if "line" in a["title"].lower()]
    if titles:
        return " / ".join(dict.fromkeys([value, *titles])).strip(" /")
    return value


def decode(raw):
    soup = BeautifulSoup(raw, "html.parser", from_encoding="utf-8")
    for table in soup.select("table.wikitable"):
        grid = {}
        header_rows = 0
        trs = table.find_all("tr")
        for r, tr in enumerate(trs):
            cells = tr.find_all(["th", "td"], recursive=False)
            if r == header_rows and all(c.name == "th" for c in cells):
                header_rows += 1
            col = 0
            for cell in cells:
                while (r, col) in grid:
                    col += 1
                width = int(cell.get("colspan", 1))
                val = cell_text(cell)
                for rr in range(r, r + int(cell.get("rowspan", 1))):
                    for cc in range(col, col + width):
                        grid[rr, cc] = val
                col += width
        fields = [grid[header_rows - 1, c] for c in sorted(c for r, c in grid if r == header_rows - 1)]
        if {"English", "Thai"}.issubset(fields):
            if len(set(fields)) != len(fields):
                raise ValueError(f"Duplicate table headers: {fields}")
            rows = [dict(zip(fields, [grid.get((r, c), "") for c in range(len(fields))]))
                    for r in range(header_rows, len(trs))]
            rows = [row for row in rows if row["English"] and row["Thai"]]
            if rows:
                return fields, rows
    raise ValueError("Wikipedia station table not found")


def main():
    fields, rows = fetch("wiki_stations.html", [URL], decode)
    print("Wikipedia headers:", fields)
    output("wiki_stations.csv", fields, rows)


if __name__ == "__main__":
    main()
