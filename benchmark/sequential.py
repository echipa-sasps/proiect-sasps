"""Compara SQL, organizarea si cache-ul pe aceleasi cereri si date M2."""

import argparse
import csv
from dataclasses import replace
from datetime import datetime, timezone
import gc
import json
from pathlib import Path
import shutil
import tempfile
from time import perf_counter
import tracemalloc

from antipattern.catalog import AntiPatternCatalog, AntiPatternJoinCatalog
from baseline.catalog import BaselineCatalog
from benchmark.metadata import capture
from benchmark.summarize import FIELDS as SUMMARY_FIELDS, summarize
from catalog.data import create_database
from catalog.variants import open_variant
from pattern.cache_proxy import CachedLibraryService
from pattern.service import LibraryService, create_pool_service, create_singleton_service


VARIANTS = dict(baseline=BaselineCatalog, antipattern=AntiPatternCatalog,
                antipattern_join=AntiPatternJoinCatalog, pattern=LibraryService,
                pattern_cache=CachedLibraryService, pattern_singleton=create_singleton_service,
                pattern_pool=create_pool_service)
DEFAULT_VARIANTS = tuple(VARIANTS)[:5]
GENERAL = ("list_books", "search_books", "search_by_author")
CACHE_SCENARIOS = ("get_book_repeated", "get_book_distinct", "get_book_blended", "read_write")
FIELDS = ["variant", "books", "scenario", "repeat", "elapsed_ms", "peak_python_kib", "sql_queries",
          "python", "sqlite", "platform",
          "run_id", "commit", "workers", "connection_policy", "pool_size", "cache_state", "operations",
          "cache_hits", "cache_misses", "cache_entries", "warm_python_kib", "retained_python_kib",
          "setup_ms", "close_ms", "correct", "error_type", "error", "memory_correct", "memory_errors",
          "memory_sql_queries", "memory_cache_hits", "memory_cache_misses", "memory_error_type", "memory_error"]
SOURCE_FILES = ["benchmark/sequential.py", "benchmark/summarize.py", "benchmark/metadata.py",
                "baseline/catalog.py", "antipattern/catalog.py", "catalog/data.py", "catalog/variants.py",
                "pattern/cache_proxy.py", "pattern/connections.py", "pattern/repository.py", "pattern/service.py"]


def request_ids(scenario: str, books: int, operations: int) -> tuple[int, ...]:
    if scenario in {"get_book_repeated", "read_write"}:
        return (1,) * operations
    if scenario == "get_book_distinct":
        return tuple(index % books + 1 for index in range(operations))
    if scenario == "get_book_blended":
        return tuple(1 if index % 2 == 0 else 2 + (index // 2) % (books - 1)
                     for index in range(operations))
    return (1,)


def execute(catalog, scenario: str, ids: tuple[int, ...]):
    if scenario == "list_books":
        return catalog.list_books()
    if scenario == "search_books":
        return catalog.search_books("000")
    if scenario == "search_by_author":
        return catalog.search_by_author("Autor 0001")
    if scenario == "read_write":
        observed = []
        for book_id in ids:
            observed.append(catalog.get_book(book_id))
            catalog.borrow_book(book_id)
            observed.append(catalog.get_book(book_id))
            catalog.return_book(book_id)
            observed.append(catalog.get_book(book_id))
        return observed
    return [catalog.get_book(book_id) for book_id in ids]


def _sample(database, variant, scenario, state, ids, expected, initial, *, memory=False):
    start = perf_counter()
    session = open_variant(variant, database, pool_size=4)
    setup_ms = (perf_counter() - start) * 1000
    tracing = False
    try:
        if memory:
            tracemalloc.start()
            tracing = True
        # Acelasi warmup SQLite/OS; numai intrarile cache sunt eliminate la rece.
        for book_id in dict.fromkeys(ids):
            session.catalog.get_book(book_id)
        if state != "warm":
            session.clear_cache()
        session.reset_metrics()
        warm_kib = tracemalloc.get_traced_memory()[0] / 1024 if memory else None
        if memory:
            tracemalloc.reset_peak()
        result, error = None, None
        start = perf_counter()
        try:
            result = execute(session.catalog, scenario, ids)
        except Exception as caught:
            error = caught
        elapsed_ms = (perf_counter() - start) * 1000
        metrics = session.metrics()
        correct = error is None and result == expected
        del result
        if memory:
            gc.collect()
            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            tracing = False
        else:
            current = peak = 0
        if scenario == "read_write":
            correct = correct and BaselineCatalog(database).list_books() == initial
        row = dict(elapsed_ms=elapsed_ms, sql_queries=metrics["sql_queries"],
                   cache_hits=metrics["cache_hits"], cache_misses=metrics["cache_misses"],
                   cache_entries=metrics["cache_entries"], correct=correct,
                   error_type=type(error).__name__ if error else "",
                   error=str(error) if error else "" if correct else "Rezultat diferit de referinta",
                   peak_python_kib=peak / 1024, retained_python_kib=current / 1024,
                   warm_python_kib=warm_kib, setup_ms=setup_ms)
    finally:
        if tracing:
            tracemalloc.stop()
        start = perf_counter()
        session.close()
        close_ms = (perf_counter() - start) * 1000
    row["close_ms"] = close_ms
    return row


def run(output: Path, sizes, repeats: int, variants, *, operations: int = 100) -> list[dict]:
    if not sizes or not variants or any(isinstance(n, bool) or not isinstance(n, int) or n < 1
                                       for n in (*sizes, repeats, operations)):
        raise ValueError("Volumele, repetarile si operatiile trebuie sa fie intregi pozitivi")
    if min(sizes) < 2 or any(variant not in VARIANTS for variant in variants):
        raise ValueError("Sunt necesare minimum doua carti si variante cunoscute")
    if operations > min(sizes):
        raise ValueError("Citirile distincte necesita cel putin operations carti in fiecare volum")
    if len(set(sizes)) != len(sizes) or len(set(variants)) != len(variants):
        raise ValueError("Configuratiile nu se repeta in aceeasi serie")
    output = Path(output)
    if output.suffix != ".csv":
        raise ValueError("Iesirea trebuie sa fie .csv")
    summary_path = output.with_name(output.stem + "-summary.csv")
    metadata_path = output.with_suffix(".json")
    for path in (output, summary_path, metadata_path):
        if path.exists():
            raise FileExistsError(f"Rezultatele existente sunt protejate: {path}")
    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = capture(SOURCE_FILES)
    metadata.update(sizes=list(sizes), repeats=repeats, operations=operations, variants=list(variants),
                    database_location=tempfile.gettempdir(), pool_size=4, journal_mode="delete",
                    memory="separate session; starts before cache warmup; retained excludes returned result",
                    cache_capacity="unbounded", warmup="same requested IDs; clear cache for cold",
                    scenario_units={"read_write": "operations cycles, 5 catalog calls per cycle",
                                    "get_book_*": "operations catalog calls", "general": "one catalog call"})
    with metadata_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(metadata, indent=2) + "\n")
    rows = []
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        with tempfile.TemporaryDirectory(prefix="sasps-sequential-") as directory:
            database = Path(directory) / "sample.db"
            for books in sizes:
                seed = Path(directory) / f"seed-{books}.db"
                create_database(seed, books)
                reference = BaselineCatalog(seed)
                initial = reference.list_books()
                expected = {name: execute(reference, name, (1,)) for name in GENERAL}
                for name in CACHE_SCENARIOS:
                    ids = request_ids(name, books, operations)
                    expected[name] = ([item for book_id in ids for item in
                                       (initial[book_id - 1], replace(initial[book_id - 1], available=False),
                                        initial[book_id - 1])]
                                      if name == "read_write" else [initial[book_id - 1] for book_id in ids])
                for repeat in range(1, repeats + 1):
                    order = list(variants)
                    offset = (repeat - 1) % len(order)
                    order = order[offset:] + order[:offset]
                    if repeat % 2 == 0:
                        order.reverse()
                    for scenario in (*GENERAL, *CACHE_SCENARIOS):
                        ids = request_ids(scenario, books, operations)
                        for variant in order:
                            if scenario in CACHE_SCENARIOS and variant not in {"pattern", "pattern_cache"}:
                                continue
                            states = ("cold", "warm") if variant == "pattern_cache" and scenario in CACHE_SCENARIOS else (
                                ("cold",) if variant == "pattern_cache" else ("none",))
                            for state in states if repeat % 2 else tuple(reversed(states)):
                                parameters = (database, variant, scenario, state, ids, expected[scenario], initial)
                                shutil.copyfile(seed, database)
                                result = _sample(*parameters)
                                shutil.copyfile(seed, database)
                                memory = _sample(*parameters, memory=True)
                                result.update(peak_python_kib=memory["peak_python_kib"],
                                              retained_python_kib=memory["retained_python_kib"],
                                              warm_python_kib=memory["warm_python_kib"],
                                              memory_correct=memory["correct"], memory_errors=int(not memory["correct"]),
                                              memory_error_type=memory["error_type"], memory_error=memory["error"],
                                              memory_sql_queries=memory["sql_queries"],
                                              memory_cache_hits=memory["cache_hits"], memory_cache_misses=memory["cache_misses"])
                                row = dict(variant=variant, books=books, scenario=scenario, repeat=repeat,
                                           python=metadata["python"], sqlite=metadata["sqlite"], platform=metadata["platform"],
                                           run_id=metadata["run_id"], commit=metadata["commit"], workers=1,
                                           connection_policy={"pattern_singleton": "singleton", "pattern_pool": "pool"}.get(variant, "per_operation"),
                                           pool_size=4 if variant == "pattern_pool" else "", cache_state=state,
                                           operations=operations if scenario in CACHE_SCENARIOS else 1, **result)
                                rows.append(row)
                                writer.writerow(row)
                                stream.flush()
                print(f"Secvential: volum {books}, {len(rows)} probe salvate", flush=True)
    with summary_path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerows(summarize(rows))
    metadata["completed_utc"] = datetime.now(timezone.utc).isoformat()
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[100, 1000, 10000, 50000])
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--operations", type=int, default=100)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(DEFAULT_VARIANTS))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = run(args.output, args.sizes, args.repeats, args.variants, operations=args.operations)
    invalid = sum(not row["correct"] or not row["memory_correct"] for row in rows)
    print(f"Probe: {len(rows)}; probe incorecte: {invalid}; rezultate: {args.output}")
    if invalid:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
