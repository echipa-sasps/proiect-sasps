"""Citeste sumarizari arhivate; nu produce si nu combina masuratori noi."""

import csv
import math
from pathlib import Path


REQUIRED = {"variant", "books", "scenario", "samples", "median_ms", "mean_ms",
            "stdev_ms", "min_ms", "max_ms", "median_peak_python_kib", "sql_queries"}
DIMENSIONS = ("run_id", "commit", "workers", "connection_policy", "pool_size", "cache_state", "operations", "iterations")


def load_summaries(paths):
    sources = []
    for path in paths:
        path = Path(path)
        if not path.is_file():
            continue
        source = dict(name=path.name, rows=[], error="")
        try:
            with path.open(newline="", encoding="utf-8-sig") as stream:
                reader = csv.DictReader(stream)
                if not REQUIRED.issubset(reader.fieldnames or []):
                    raise ValueError("Lipsesc coloane din formatul comun de sumar")
                for row in reader:
                    for field in ("median_ms", "mean_ms", "stdev_ms", "min_ms", "max_ms", "median_peak_python_kib"):
                        number = float(row[field])
                        if not math.isfinite(number) or number < 0:
                            raise ValueError("Valoare numerică invalidă")
                    if int(row["books"]) < 1 or int(row["samples"]) < 1:
                        raise ValueError("Volum sau număr de probe invalid")
                    source["rows"].append({**row, **{key: row.get(key) or "neprecizat" for key in DIMENSIONS}})
        except (OSError, ValueError, TypeError, csv.Error) as error:
            source["rows"] = []
            source["error"] = str(error)
        sources.append(source)
    return sources
