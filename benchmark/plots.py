"""Grafice PNG/SVG din sumarizari, cu conditii separate si date verificabile."""

import argparse
from collections import defaultdict
import csv
import os
from pathlib import Path
import tempfile

from benchmark.summarize import DIMENSIONS


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def run(sequential: Path, concurrent: Path, metrics: Path, output: Path) -> list[Path]:
    # Matplotlib are nevoie de un cache scriibil si de backend fara fereastra in WSL.
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "sasps-matplotlib-cache"))
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    seq, conc, radon = read_csv(sequential), read_csv(concurrent), read_csv(metrics)
    for row in [*seq, *conc]:
        if int(row.get("invalid_samples", 0)) or (
            row.get("correct_samples") is not None and int(row["correct_samples"]) != int(row["samples"])
        ):
            raise ValueError("Graficele comparative necesita probe corecte")
    output.mkdir(parents=True)
    saved = []

    def save(figure, name):
        figure.tight_layout()
        for extension in ("png", "svg"):
            path = output / f"{name}.{extension}"
            figure.savefig(path, dpi=160)
            saved.append(path)
        plt.close(figure)

    def lines(axis, rows, xkey, metric, ylabel):
        groups = defaultdict(list)
        for row in rows:
            label = f"{row['variant']} / {row.get('cache_state', '')}"
            if row.get("pool_size"):
                label += f" / pool={row['pool_size']}"
            groups[label].append(row)
        for label, samples in sorted(groups.items()):
            samples.sort(key=lambda row: int(row[xkey]))
            xs, ys = [int(row[xkey]) for row in samples], [float(row[metric]) for row in samples]
            if len(set(xs)) != len(xs):
                raise ValueError("Conditii duplicate pe aceeasi curba; nu combinam serii diferite")
            if metric == "median_ms":
                errors = [[max(0, y - float(row['min_ms'])) for y, row in zip(ys, samples)],
                          [max(0, float(row['max_ms']) - y) for y, row in zip(ys, samples)]]
                axis.errorbar(xs, ys, yerr=errors, marker="o", capsize=3, label=label)
            else:
                axis.plot(xs, ys, marker="o", label=label)
        axis.set(xlabel="Books" if xkey == "books" else "Workers", ylabel=ylabel)
        if xkey == "books":
            axis.set_xscale("log")
        if metric == "median_ms":
            axis.set_yscale("log")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=7)

    seq_groups = defaultdict(list)
    for row in seq:
        key = (row["scenario"], *(row.get(field, "") for field in DIMENSIONS))
        # cache_state apartine curbelor, nu unui panel separat.
        key = tuple(value for index, value in enumerate(key) if index != 1 + DIMENSIONS.index("cache_state"))
        seq_groups[key].append(row)
    for index, (key, rows) in enumerate(seq_groups.items(), 1):
        figure, axis = plt.subplots(figsize=(9, 5))
        lines(axis, rows, "books", "median_ms", "Batch median, ms (log); whiskers min-max")
        axis.set_title(f"{key[0]} | run={rows[0]['run_id'][:8]} | calls/cycles={rows[0]['operations']}")
        save(figure, f"sequential-{index:02d}-time")
        if key[0].startswith("get_book") or key[0] == "read_write":
            figure, axes = plt.subplots(1, 2, figsize=(13, 5))
            lines(axes[0], rows, "books", "sql_queries", "SQL instructions")
            lines(axes[1], rows, "books", "median_retained_python_kib", "Retained Python, KiB (session)")
            figure.suptitle(f"{key[0]} | run={rows[0]['run_id'][:8]} | calls/cycles={rows[0]['operations']}")
            save(figure, f"cache-{index:02d}-sql-memory")

    conc_groups = defaultdict(list)
    for row in conc:
        key = (row["run_id"], row["commit"], row["scenario"], row["iterations"], row["cache_state"])
        conc_groups[key].append(row)
    for index, (key, rows) in enumerate(conc_groups.items(), 1):
        sizes = sorted({int(row["books"]) for row in rows})
        figure, axes = plt.subplots(len(sizes), 2, figsize=(13, 4 * len(sizes)), squeeze=False)
        for axes_row, size in zip(axes, sizes):
            selected = [row for row in rows if int(row["books"]) == size]
            lines(axes_row[0], selected, "workers", "median_ms", "Batch median, ms (log); min-max")
            lines(axes_row[1], selected, "workers", "median_successes_per_second", "Successful catalog calls/s")
            for axis in axes_row:
                axis.set_title(f"{size} books")
        figure.suptitle(f"{key[2]} | run={key[0][:8]} | iterations={key[3]}")
        save(figure, f"concurrent-{index:02d}")
    selected = [row for row in radon if row["scope"] in {
        "monolith_join_effective", "repository_facade_core", "layered_with_connection_infrastructure"}]
    figure, axes = plt.subplots(1, 3, figsize=(14, 5))
    labels = [row["scope"].replace("_", "\n") for row in selected]
    for axis, field in zip(axes, ("sloc", "cc_max", "maintainability_index")):
        axis.bar(labels, [float(row[field]) for row in selected])
        axis.set_title(field)
        axis.tick_params(axis="x", labelsize=7)
    figure.suptitle("Radon: distinct scopes; infrastructure includes additional functionality")
    save(figure, "maintainability")
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sequential", type=Path, required=True)
    parser.add_argument("--concurrent", type=Path, required=True)
    parser.add_argument("--metrics", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    run(args.sequential, args.concurrent, args.metrics, args.output_dir)


if __name__ == "__main__":
    main()
