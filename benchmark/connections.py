"""Microbenchmark pentru provider-ele persoanei 2, separat de benchmark-ul comun.

Unitatea masurata este un context: un SELECT sau doua UPDATE-uri atomice
(imprumut/returnare). Nu masoara serviciile Repository/Facade sau memoria.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sqlite3
import statistics
import subprocess
import tempfile
from threading import Barrier
from time import perf_counter
from uuid import uuid4

from catalog.data import create_database
from pattern.connections import (
    PerOperationProvider, PoolConnectionProvider, SingletonConnectionProvider,
)


PROVIDERS = {
    "per_operation": PerOperationProvider,
    "singleton": SingletonConnectionProvider,
    "pool": PoolConnectionProvider,
}
FIELDS = [
    "run_id", "connection_policy", "books", "workers", "pool_size", "scenario",
    "repeat", "operations", "successes", "acquire_timeouts", "sqlite_errors",
    "unexpected_errors", "first_error", "setup_ms", "elapsed_ms", "close_ms",
    "total_acquire_ms", "successes_per_second", "sql_queries",
]


def _batch(provider, workers: int, operations: int, scenario: str) -> dict:
    ready = Barrier(workers + 1, timeout=30)

    def work(worker):
        result = dict(successes=0, acquire_timeouts=0, sqlite_errors=0,
                      unexpected_errors=0, first_error="", total_acquire_ms=0.0)
        ready.wait()
        for _ in range(worker, operations, workers):
            acquisition_start = perf_counter()
            acquired = False
            try:
                with provider.connection() as connection:
                    result["total_acquire_ms"] += (perf_counter() - acquisition_start) * 1000
                    acquired = True
                    book_id = worker + 1
                    if scenario == "read":
                        row = connection.execute(
                            "SELECT id, available FROM books WHERE id = ?", (book_id,),
                        ).fetchone()
                        if row != (book_id, 1):
                            raise RuntimeError(f"Rezultat incorect: {row}")
                    else:
                        for available in (0, 1):
                            cursor = connection.execute(
                                "UPDATE books SET available = ? WHERE id = ? AND available = ?",
                                (available, book_id, 1 - available),
                            )
                            if cursor.rowcount != 1:
                                raise RuntimeError("Tranzitie de disponibilitate incorecta")
                result["successes"] += 1
            except Exception as error:
                if not acquired:
                    result["total_acquire_ms"] += (perf_counter() - acquisition_start) * 1000
                category = ("acquire_timeouts" if isinstance(error, TimeoutError) else
                            "sqlite_errors" if isinstance(error, sqlite3.Error) else "unexpected_errors")
                result[category] += 1
                if not result["first_error"]:
                    result["first_error"] = f"{type(error).__name__}: {error}"
        return result

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(work, worker) for worker in range(workers)]
        start = perf_counter()
        ready.wait()
        parts = [future.result() for future in futures]
        elapsed_ms = (perf_counter() - start) * 1000
    result = {key: sum(part[key] for part in parts) for key in (
        "successes", "acquire_timeouts", "sqlite_errors", "unexpected_errors", "total_acquire_ms",
    )}
    result.update(elapsed_ms=elapsed_ms, first_error=next(
        (part["first_error"] for part in parts if part["first_error"]), ""),
        successes_per_second=result["successes"] / (elapsed_ms / 1000),
        sql_queries=provider.query_count)
    return result


def _metadata(books, operations, repeats, workers) -> dict:
    root = Path(__file__).resolve().parents[1]
    metadata = dict(
        run_id=uuid4().hex, started_utc=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(),
        sqlite=sqlite3.sqlite_version, platform=platform.platform(),
        books=books, operations=operations, repeats=repeats, workers=list(workers),
        pool_size=4, acquisition_timeout_seconds=5, sqlite_timeout_seconds=5,
        journal_mode="delete", foreign_keys=True, unit="provider_context",
        scenarios={"read": "one SELECT", "write_pair": "two UPDATEs in one transaction"},
        database_location=tempfile.gettempdir(), warmup="one context per connection",
        source_sha256={
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ("pattern/connections.py", "benchmark/connections.py", "catalog/data.py")
        },
    )
    try:
        metadata["base_commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL,
        ).strip()
        metadata["worktree_dirty"] = bool(subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=root, text=True, stderr=subprocess.DEVNULL,
        ).strip())
    except (OSError, subprocess.CalledProcessError):
        metadata.update(base_commit=None, worktree_dirty=None)
    return metadata


def _summaries(rows: list[dict]) -> list[dict]:
    grouped = {}
    dimensions = ("run_id", "connection_policy", "books", "workers", "pool_size", "scenario", "operations")
    for row in rows:
        grouped.setdefault(tuple(row[key] for key in dimensions), []).append(row)
    summaries = []
    for key, samples in grouped.items():
        elapsed = [row["elapsed_ms"] for row in samples]
        summary = dict(zip(dimensions, key))
        summary.update(
            samples=len(samples), median_ms=statistics.median(elapsed),
            mean_ms=statistics.mean(elapsed), stdev_ms=statistics.stdev(elapsed) if len(elapsed) > 1 else 0,
            min_ms=min(elapsed), max_ms=max(elapsed),
        )
        for metric in ("setup_ms", "close_ms", "total_acquire_ms", "successes_per_second", "sql_queries"):
            summary[f"median_{metric}"] = statistics.median(row[metric] for row in samples)
        for metric in ("successes", "acquire_timeouts", "sqlite_errors", "unexpected_errors"):
            summary[f"total_{metric}"] = sum(row[metric] for row in samples)
        summaries.append(summary)
    return summaries


def run(output: Path, *, books: int = 1000, operations: int = 100,
        repeats: int = 10, workers: tuple[int, ...] = (1, 4, 8)) -> list[dict]:
    if not workers or any(isinstance(n, bool) or not isinstance(n, int) or n < 1
                          for n in (books, operations, repeats, *workers)):
        raise ValueError("Volumele, operatiile, repetarile si workerii trebuie sa fie intregi pozitivi")
    if books < max(workers) or operations < max(workers) or len(set(workers)) != len(workers):
        raise ValueError("Fiecare worker trebuie sa aiba o carte si operatii; workerii nu se repeta")
    output = Path(output)
    summary_path = output.with_name(output.stem + "-summary.csv")
    metadata_path = output.with_suffix(".json")
    if len({output, summary_path, metadata_path}) != 3:
        raise ValueError("Foloseste un nume de iesire CSV distinct de metadatele JSON")
    for path in (output, summary_path, metadata_path):
        if path.exists():
            raise FileExistsError(f"Rezultatele existente sunt protejate: {path}")
    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = _metadata(books, operations, repeats, workers)
    rows = []
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        with tempfile.TemporaryDirectory(prefix="sasps-connections-") as directory:
            for repeat in range(1, repeats + 1):
                # Rotatia si inversarea reduc efectul ordinii intre repetari.
                policies = list(PROVIDERS)
                offset = (repeat - 1) % len(policies)
                policies = policies[offset:] + policies[:offset]
                if repeat % 2 == 0:
                    policies.reverse()
                for worker_count in workers:
                    for scenario in ("read", "write_pair"):
                        for policy in policies:
                            database = Path(directory) / f"{repeat}-{worker_count}-{scenario}-{policy}.db"
                            create_database(database, books)
                            start = perf_counter()
                            provider = PROVIDERS[policy](database)
                            setup_ms = (perf_counter() - start) * 1000
                            try:
                                for _ in range(4 if policy == "pool" else 1):
                                    with provider.connection() as connection:
                                        connection.execute("SELECT id FROM books WHERE id = 1").fetchone()
                                provider.reset_metrics()
                                result = _batch(provider, worker_count, operations, scenario)
                            finally:
                                start = perf_counter()
                                provider.close()
                                close_ms = (perf_counter() - start) * 1000
                            with closing(sqlite3.connect(database)) as observer:
                                if observer.execute("SELECT count(*) FROM books WHERE available = 1").fetchone() != (books,):
                                    raise RuntimeError("Benchmark-ul a lasat date incorecte")
                            row = dict(
                                run_id=metadata["run_id"], connection_policy=policy,
                                books=books, workers=worker_count, pool_size=4 if policy == "pool" else "",
                                scenario=scenario, repeat=repeat, operations=operations,
                                setup_ms=setup_ms, close_ms=close_ms, **result,
                            )
                            rows.append(row)
                            writer.writerow(row)
                            stream.flush()
                            database.unlink()
    metadata["completed_utc"] = datetime.now(timezone.utc).isoformat()
    with metadata_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(metadata, indent=2) + "\n")
    summaries = _summaries(rows)
    with summary_path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--books", type=int, default=1000)
    parser.add_argument("--operations", type=int, default=100)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 4, 8])
    args = parser.parse_args()
    rows = run(args.output, books=args.books, operations=args.operations,
               repeats=args.repeats, workers=tuple(args.workers))
    errors = sum(row[key] for row in rows for key in ("acquire_timeouts", "sqlite_errors", "unexpected_errors"))
    print(f"Probe: {len(rows)}; erori: {errors}; rezultate: {args.output}")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
