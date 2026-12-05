import osm
import traffy
import weather
import wiki


def main():
    errors = []
    for source in (osm, wiki, traffy, weather):
        try:
            source.main()
        except Exception as exc:
            print(f"{source.__name__}: failed: {exc}", flush=True)
            errors.append(source.__name__)
    if errors:
        raise SystemExit("Failed sources: " + ", ".join(errors))


if __name__ == "__main__":
    main()
