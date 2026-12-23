"""Prüft lokal die Wertdefinitionen einer Lieferung aus ein oder zwei TPZ2."""

import argparse
import json
from pathlib import Path
from zipfile import BadZipFile

from vergleich import analyze_value_dependencies, read_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", type=Path, nargs="+", help="Ein oder zwei TPZ2-Dateien")
    parser.add_argument("--soll", type=Path, help="Unabhängige JSON-Liste beabsichtigter Wert-IDs")
    args = parser.parse_args()
    try:
        expected = None
        if args.soll is not None:
            expected = read_json(args.soll)
            if not isinstance(expected, list):
                raise ValueError("Liefersoll: JSON-Liste von Wert-IDs erforderlich")
        result = analyze_value_dependencies(args.exports, expected)
    except (OSError, ValueError, BadZipFile, KeyError, TypeError, RuntimeError) as error:
        parser.exit(2, f"Wertlieferprüfung fehlgeschlagen: {error}\n")

    print(json.dumps(result, ensure_ascii=False, indent=2))
    complete = result["sollvollstaendigkeit"] == "vollständig"
    return 0 if complete and not result["fehlende_benutzte_definitionen"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
