"""Centralizeaza modificarile reale ale extensiei; timpii lipsa raman lipsa."""

import argparse
import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(output: Path, sources: dict[str, Path] | None = None) -> list[dict]:
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    if sources is None:
        sources = {f"persoana{person}": ROOT / f"rezultate/etapa2/persoana{person}/efort/changes.csv"
                   for person in (2, 3)}
    rows = []
    for person, source in sources.items():
        with Path(source).open(newline="", encoding="utf-8") as stream:
            for record in csv.DictReader(stream):
                row = dict(person=person, variant=record["attempt"], order=int(record["order"]),
                           base_commit=record["base_commit"],
                           active_minutes=record.get("active_minutes", record.get("human_active_minutes", "")),
                           acceptance_tests=int(record["acceptance_tests_passed"]),
                           regression_tests=int(record.get("regression_tests_passed",
                                                          record.get("isolated_regression_tests_passed", 0))))
                for scope in ("application", "tests"):
                    for metric in ("files", "added_lines", "removed_lines"):
                        row[f"{scope}_{metric}"] = int(record[f"{scope}_{metric}"])
                rows.append(row)
    if not rows:
        raise ValueError("Nu exista inregistrari de centralizat")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)


if __name__ == "__main__":
    main()
