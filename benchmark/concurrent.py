"""Scenarii concurente M2 pe serviciile reale, fara cache: 1/4/8 workeri."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
from statistics import mean, median, stdev
import tempfile
from threading import Barrier
from time import perf_counter
import tracemalloc

from benchmark.metadata import capture
from catalog.contract import CatalogError
from catalog.data import create_database
from catalog.variants import open_variant


VARIANTS = {"pattern": "per_operation", "pattern_singleton": "singleton", "pattern_pool": "pool"}
SCENARIOS = ("read", "read_write")
ERRORS = ("domain_errors", "sqlite_errors", "acquire_timeouts", "validation_errors", "unexpected_errors")
DIMENSIONS = ("run_id", "commit", "variant", "books", "scenario", "workers",
              "connection_policy", "pool_size", "cache_state", "iterations")
FIELDS = [*DIMENSIONS, "repeat", "expected_operations", "attempted_operations",
          "successful_operations", "completed_iterations", *ERRORS, "first_error",
          "correct", "elapsed_ms", "successes_per_second", "sql_queries", "setup_ms",
          "close_ms", "peak_python_kib", "memory_errors", "memory_correct", "memory_sql_queries"]


def run_batch(catalog, *, books: int, workers: int, iterations: int, scenario: str) -> dict:
    """Citiri sau secvente read/borrow/read/return/read pe carti distincte per worker."""
    if scenario not in SCENARIOS or workers < 1 or iterations < workers or books < workers:
        raise ValueError("Scenariu invalid sau insuficiente carti/iteratii pentru workeri")
    ready = Barrier(workers + 1, timeout=30)

    def work(worker):
        counters = dict(attempted_operations=0, successful_operations=0,
                        completed_iterations=0, first_error="", **dict.fromkeys(ERRORS, 0))
        ready.wait()
        for index in range(worker, iterations, workers):
            # Clase de resturi distincte: doi workeri nu modifica aceeasi carte.
            count = (books - worker - 1) // workers + 1
            book_id = worker + 1 + workers * ((index // workers) % count)
            sequence = (("get_book", True),) if scenario == "read" else (
                ("get_book", True), ("borrow_book", None), ("get_book", False),
                ("return_book", None), ("get_book", True),
            )
            for operation, available in sequence:
                counters["attempted_operations"] += 1
                try:
                    result = getattr(catalog, operation)(book_id)
                    if available is not None and (
                        result is None or result.id != book_id or result.available != available
                    ):
                        raise AssertionError(f"Stare incorecta pentru cartea {book_id}: {result}")
                    counters["successful_operations"] += 1
                except Exception as error:
                    if isinstance(error, CatalogError):
                        category = "domain_errors"
                    elif isinstance(error, sqlite3.Error):
                        category = "sqlite_errors"
                    elif isinstance(error, TimeoutError):
                        category = "acquire_timeouts"
                    elif isinstance(error, AssertionError):
                        category = "validation_errors"
                    else:
                        category = "unexpected_errors"
                    counters[category] += 1
                    if not counters["first_error"]:
                        counters["first_error"] = f"{type(error).__name__}: {error}"
                    break
            else:
                counters["completed_iterations"] += 1
        return counters

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(work, worker) for worker in range(workers)]
        started = perf_counter()
        ready.wait()
        results = [future.result() for future in futures]
        elapsed_ms = (perf_counter() - started) * 1000
    counters = {key: sum(result[key] for result in results) for key in (
        "attempted_operations", "successful_operations", "completed_iterations", *ERRORS,
    )}
    counters.update(
        first_error=next((result["first_error"] for result in results if result["first_error"]), ""),
        elapsed_ms=elapsed_ms, expected_operations=iterations * (1 if scenario == "read" else 5),
        successes_per_second=counters["successful_operations"] / (elapsed_ms / 1000),
    )
    return counters


def _sample(database: Path, variant: str, *, books, workers, iterations, scenario, memory=False) -> dict:
    started = perf_counter()
    session = open_variant(variant, database, pool_size=4)
    setup_ms = (perf_counter() - started) * 1000
    try:
        # Incazire separata; in pool trecem prin toate cele patru conexiuni.
        for _ in range(4 if variant == "pattern_pool" else 1):
            session.catalog.get_book(1)
        session.reset_metrics()
        if memory:
            tracemalloc.start()
        try:
            result = run_batch(session.catalog, books=books, workers=workers,
                               iterations=iterations, scenario=scenario)
            peak = tracemalloc.get_traced_memory()[1] / 1024 if memory else None
        finally:
            if memory:
                tracemalloc.stop()
        result["sql_queries"] = session.metrics()["sql_queries"]
        # Verificarea finala este in afara timpului/SQL-ului lotului.
        final = session.catalog.list_books()
        result["correct"] = (result["completed_iterations"] == iterations
                             and len(final) == books and all(book.available for book in final)
                             and [book.id for book in final] == list(range(1, books + 1)))
    finally:
        started = perf_counter()
        session.close()
        close_ms = (perf_counter() - started) * 1000
    result.update(setup_ms=setup_ms, close_ms=close_ms, peak_python_kib=peak)
    return result


def summarize(rows: list[dict]) -> list[dict]:
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[key] for key in DIMENSIONS), []).append(row)
    summary = []
    for dimensions, samples in groups.items():
        times = [row["elapsed_ms"] for row in samples]
        item = dict(zip(DIMENSIONS, dimensions))
        item.update(samples=len(samples), median_ms=median(times), mean_ms=mean(times),
                    stdev_ms=stdev(times) if len(times) > 1 else 0, min_ms=min(times), max_ms=max(times),
                    median_peak_python_kib=median(row["peak_python_kib"] for row in samples),
                    sql_queries="/".join(map(str, sorted({row["sql_queries"] for row in samples}))))
        for metric in ("successes_per_second", "setup_ms", "close_ms"):
            item[f"median_{metric}"] = median(row[metric] for row in samples)
        for metric in ("successful_operations", "attempted_operations", *ERRORS, "memory_errors"):
            item[f"total_{metric}"] = sum(row[metric] for row in samples)
        item["correct_samples"] = sum(row["correct"] and row["memory_correct"] for row in samples)
        summary.append(item)
    return summary


def run(output: Path, *, sizes=(1000,), iterations=100, repeats=10,
        workers=(1, 4, 8), variants=tuple(VARIANTS)) -> list[dict]:
    if not sizes or not workers or not variants or any(
        isinstance(n, bool) or not isinstance(n, int) or n < 1
        for n in (*sizes, *workers, iterations, repeats)
    ):
        raise ValueError("Dimensiunile, iteratiile si repetarile trebuie sa fie intregi pozitivi")
    if min(sizes) < max(workers) or iterations < max(workers):
        raise ValueError("Fiecare worker trebuie sa aiba carti si iteratii")
    if any(variant not in VARIANTS for variant in variants):
        raise ValueError("Benchmark-ul compara numai cele trei politici fara cache")
    if any(len(set(values)) != len(values) for values in (sizes, workers, variants)):
        raise ValueError("Configuratiile nu se repeta in aceeasi serie")
    output = Path(output)
    if output.suffix != ".csv":
        raise ValueError("Iesirea trebuie sa fie un fisier .csv")
    summary_path = output.with_name(output.stem + "-summary.csv")
    metadata_path = output.with_suffix(".json")
    for path in (output, summary_path, metadata_path):
        if path.exists():
            raise FileExistsError(f"Rezultatele existente sunt protejate: {path}")
    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = capture(["benchmark/concurrent.py", "benchmark/metadata.py", "catalog/data.py",
                        "catalog/variants.py", "pattern/connections.py", "pattern/repository.py",
                        "pattern/service.py"])
    metadata.update(sizes=list(sizes), workers=list(workers), variants=list(variants),
                    iterations=iterations, repeats=repeats, pool_size=4, cache_state="none",
                    database_location=tempfile.gettempdir(), sqlite_timeout_seconds=5,
                    acquisition_timeout_seconds=5, journal_mode="delete", foreign_keys=True,
                    memory="tracemalloc: separate fresh session, excludes provider setup; includes workers",
                    scenarios={"read": "get_book", "read_write": "get/borrow/get/return/get"},
                    timing_unit="whole batch", throughput_unit="successful catalog operations per second")
    with metadata_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(metadata, indent=2) + "\n")
    rows = []
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        with tempfile.TemporaryDirectory(prefix="sasps-services-") as directory:
            database = Path(directory) / "sample.db"
            for books in sizes:
                seed = Path(directory) / f"seed-{books}.db"
                create_database(seed, books)
                for repeat in range(1, repeats + 1):
                    offset = (repeat - 1) % len(variants)
                    order = list(variants[offset:] + variants[:offset])
                    if repeat % 2 == 0:
                        order.reverse()
                    for worker_count in workers:
                        for scenario in SCENARIOS:
                            for variant in order:
                                parameters = dict(books=books, workers=worker_count,
                                                  iterations=iterations, scenario=scenario)
                                shutil.copyfile(seed, database)
                                result = _sample(database, variant, **parameters)
                                shutil.copyfile(seed, database)
                                memory = _sample(database, variant, memory=True, **parameters)
                                result.update(peak_python_kib=memory["peak_python_kib"],
                                              memory_errors=sum(memory[key] for key in ERRORS),
                                              memory_correct=memory["correct"],
                                              memory_sql_queries=memory["sql_queries"])
                                row = dict(run_id=metadata["run_id"], commit=metadata["commit"],
                                           variant=variant, books=books, scenario=scenario,
                                           workers=worker_count, connection_policy=VARIANTS[variant],
                                           pool_size=4 if variant == "pattern_pool" else "",
                                           cache_state="none", iterations=iterations, repeat=repeat, **result)
                                rows.append(row)
                                writer.writerow(row)
                                stream.flush()
                print(f"Volum {books}: {len(rows)} probe salvate", flush=True)
    summaries = summarize(rows)
    with summary_path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    metadata["completed_utc"] = datetime.now(timezone.utc).isoformat()
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sizes", nargs="+", type=int, default=[1000])
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--workers", nargs="+", type=int, default=[1, 4, 8])
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    args = parser.parse_args()
    rows = run(args.output, sizes=tuple(args.sizes), workers=tuple(args.workers),
               variants=tuple(args.variants), iterations=args.iterations, repeats=args.repeats)
    errors = sum(sum(row[key] for key in (*ERRORS, "memory_errors")) for row in rows)
    incorrect = sum(not row["correct"] or not row["memory_correct"] for row in rows)
    print(f"Probe: {len(rows)}; erori: {errors}; probe incorecte: {incorrect}; rezultate: {args.output}")
    if errors or incorrect:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
