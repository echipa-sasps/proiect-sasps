"""Sumar comun M1/M2, fara combinarea seriilor sau configuratiilor diferite."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
import math
from statistics import mean, median, stdev

DIMENSIONS = ("run_id", "commit", "workers", "connection_policy", "pool_size",
              "cache_state", "operations", "iterations", "python", "sqlite", "platform")
M1_FIELDS = ["variant", "books", "scenario", "samples",
          "median_ms", "mean_ms", "stdev_ms", "min_ms", "max_ms",
          "median_peak_python_kib", "sql_queries"]
EXTRA_METRICS = ("cache_hits", "cache_misses", "cache_entries", "retained_python_kib",
                 "warm_python_kib", "setup_ms", "close_ms", "successes_per_second")
FIELDS = [*M1_FIELDS, *DIMENSIONS, *(f"median_{key}" for key in EXTRA_METRICS),
          "valid_samples", "invalid_samples"]


def number(row: dict, key: str) -> float:
    value = float(row[key])
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"Valoare invalida pentru {key}: {row[key]}")
    return value


def valid(row: dict) -> bool:
    return all(str(row.get(key, "True")).lower() in {"true", "1"} for key in ("correct", "memory_correct"))


def summarize(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["variant"], int(row["books"]), row["scenario"],
                *(str(row.get(key, "") or "") for key in DIMENSIONS))].append(row)
    summary = []
    for (variant, books, scenario, *dimensions), samples in groups.items():
        times = [number(sample, "elapsed_ms") for sample in samples]
        memory = [number(sample, "peak_python_kib") for sample in samples]
        queries = sorted({int(sample["sql_queries"]) for sample in samples})
        item = dict(
            variant=variant, books=books, scenario=scenario, samples=len(samples),
            median_ms=f"{median(times):.4f}", mean_ms=f"{mean(times):.4f}",
            stdev_ms=f"{stdev(times):.4f}" if len(times) > 1 else "0.0000",
            min_ms=f"{min(times):.4f}", max_ms=f"{max(times):.4f}",
            median_peak_python_kib=f"{median(memory):.3f}",
            # De obicei o singura valoare; mai multe inseamna probe neuniforme.
            sql_queries="/".join(map(str, queries)),
            valid_samples=sum(valid(sample) for sample in samples),
            invalid_samples=sum(not valid(sample) for sample in samples),
            **dict(zip(DIMENSIONS, dimensions)),
        )
        for metric in EXTRA_METRICS:
            values = [number(sample, metric) for sample in samples if sample.get(metric) not in (None, "")]
            item[f"median_{metric}"] = median(values) if values else ""
        summary.append(item)
    summary.sort(key=lambda item: (item["scenario"], item["books"], item["variant"],
                                   *(item[key] for key in DIMENSIONS)))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path("rezultate/sumar.csv"))
    args = parser.parse_args()
    rows = []
    for path in args.inputs:
        with path.open(newline="", encoding="utf-8") as stream:
            rows.extend(csv.DictReader(stream))
    summary = summarize(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(summary)
    for item in summary:
        print(f"{item['scenario']:<18} {item['books']:>6} {item['variant']:<17} "
              f"{item['median_ms']:>11} ms  sql={item['sql_queries']}")
    print(f"Sumar: {args.output}")


if __name__ == "__main__":
    main()
