"""Evaluarea comuna M2: masuratori, verificari, Radon, grafice si sinteza."""

import argparse
from datetime import datetime, timezone
from importlib.util import find_spec
from importlib.metadata import version
import json
from pathlib import Path

from benchmark import cache_checks, concurrent, effort, maintainability, plots, sequential
from benchmark.metadata import capture


def _report(output, seq, conc, effort_rows, cache):
    largest = max(int(row["books"]) for row in seq)
    source = output / "secvential-summary.csv"
    seq_summary = plots.read_csv(source)
    conc_summary = plots.read_csv(output / "concurenta-summary.csv")
    lines = ["# Analiza comparativa M2", "",
             f"Date reale: {len(seq)} probe secventiale si {len(conc)} probe concurente. "
             "Fiecare proba are o trecere separata de memorie.", "",
             "Configuratia si hash-urile surselor sunt in `manifest.json` si JSON-urile fiecarei serii. "
             "CSV-urile pastreaza media, mediana, abaterea standard, min/max si numarul probelor.", "",
             f"## Comparatii la {largest} carti", "",
             "| Varianta | Scenariu | Cache | Probe | Mediana ms | Media ms | SD ms | SQL | Hit-uri | Miss-uri |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in seq_summary:
        if int(row["books"]) != largest:
            continue
        values = [row[key] for key in ("variant", "scenario", "cache_state", "samples", "median_ms",
                                       "mean_ms", "stdev_ms", "sql_queries", "median_cache_hits", "median_cache_misses")]
        lines.append("| " + " | ".join(str(value) if value != "" else "—" for value in values) + " |")
    lines += ["", "## Interpretare", "",
              "- N+1 se evalueaza fata de monolitul JOIN, cu aceleasi date si conexiune per operatie. "
              "SQL-ul la listare creste cu numarul de carti in N+1; JOIN ramane o interogare.",
              "- Monolitul JOIN si Repository/Facade separa costul organizarii de strategia SQL. "
              "Diferentele de timp mici nu demonstreaza superioritatea unei arhitecturi.",
              "- La citirea repetata, cache-ul rece are un miss initial; cel cald evita citirile SQL. "
              "La ID-uri distincte, cache-ul rece are multe miss-uri si retine obiecte suplimentare. "
              "Incalzirea cache-ului cald este exclusa din timp si pastrata in memoria sesiunii.",
              "- Imprumutul si returnarea invalideaza intrarea afectata. Citirile de dupa fiecare "
              "scriere sunt verificate fata de starea asteptata; reducerea SQL-ului nu garanteaza "
              "o reducere proportionala a timpului cand domina commit-urile SQLite.",
              "- Cache-ul este nelimitat si local instantei. O scriere externa poate lasa date vechi; "
              "cautarea delegata vede baza curenta, iar clear_cache reface citirea detaliilor. "
              f"Demonstratie efectuata: {cache['external_write_stale_read_demonstrated']}.",
              "- Memoria este Python/tracemalloc, nu RSS sau memoria totala SQLite. Retentia include "
              "obiectele sesiunii ramase dupa eliminarea rezultatului, nu doar cache-ul izolat.", "",
              f"## Concurenta la {largest} carti", "",
              "| Varianta | Scenariu | Workeri | Probe | Mediana ms | Operatii reusite/s |",
              "|---|---|---:|---:|---:|---:|"]
    for row in conc_summary:
        if int(row["books"]) == largest:
            lines.append("| " + " | ".join(row[key] for key in (
                "variant", "scenario", "workers", "samples", "median_ms", "median_successes_per_second")) + " |")
    lines += ["", "SQLite permite un singur scriitor simultan; reutilizarea conexiunilor reduce "
              "deschiderile, dar adauga sincronizare si resurse persistente. Pool-ul nu garanteaza "
              "accelerare pentru operatii mici. Separa citirile de scrieri si compara acelasi numar "
              "de cicluri; un ciclu read_write contine cinci apeluri de catalog.", "",
              "## Organizare si efort", "",
              "Raportul `mentenabilitate.csv` include metodele mostenite ale monolitului JOIN si "
              "infrastructura conexiunilor pe straturi. MI este recalculat pentru sursele combinate. "
              "Responsabilitatile suplimentare ale infrastructurii trebuie considerate la interpretare.", "",
              "| Persoana | Varianta | Ordine | Fisiere aplicatie | Linii adaugate aplicatie | Fisiere teste | Linii teste | Minute active |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in effort_rows:
        lines.append("| " + " | ".join(str(row[key]) if row[key] != "" else "nemasurat" for key in (
            "person", "variant", "order", "application_files", "application_added_lines",
            "tests_files", "tests_added_lines", "active_minutes")) + " |")
    lines += ["", "Comparatia extensiei verifica aceeasi cautare dupa autor; numaratorile "
              "exclud integrarea conexiunilor si UI-ul. Timpii activi lipsesc din surse si raman "
              "nemasurati; nu se poate deduce productivitatea sau independenta incercarilor din aceste date.", "",
              "## Grafice si reproducere", "",
              "[Grafice PNG/SVG](grafice/) — mediana si min/max pentru timp, SQL, memorie, debit si Radon. "
              "Fiecare curba pastreaza conditiile seriei; rezultatele M1 nu sunt reunite cu M2.", "",
              "Rulati benchmark-ul fara alte sarcini concurente. Nu extrapolati aceste probe locale "
              "la alte masini sau alte proportii de cereri. Capacitatea limitata a cache-ului si "
              "varierea pool-ului raman experimente M3.", ""]
    (output / "analiza.md").write_text("\n".join(lines), encoding="utf-8")


def run(output: Path, *, sizes=(100, 1000, 10000, 50000), repeats=10, operations=100, iterations=100):
    if not sizes or any(isinstance(n, bool) or not isinstance(n, int) or n < 1
                        for n in (*sizes, repeats, operations, iterations)):
        raise ValueError("Configuratia trebuie sa contina intregi pozitivi")
    if min(sizes) < 8 or iterations < 8 or len(set(sizes)) != len(sizes):
        raise ValueError("Concurenta necesita minimum 8 carti/iteratii si volume distincte")
    if operations > min(sizes):
        raise ValueError("Citirile distincte necesita operations <= cel mai mic volum")
    for package in ("radon", "matplotlib"):
        if find_spec(package) is None:
            raise RuntimeError("Instaleaza dependentele: python -m pip install -r requirements-dev.txt")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    manifest = capture([*sequential.SOURCE_FILES, "benchmark/concurrent.py", "benchmark/maintainability.py",
                        "benchmark/suite.py", "benchmark/cache_checks.py", "benchmark/effort.py", "benchmark/plots.py",
                        "rezultate/etapa2/persoana2/efort/changes.csv", "rezultate/etapa2/persoana3/efort/changes.csv",
                        "requirements-dev.txt"])
    manifest.update(status="running", sizes=list(sizes), repeats=repeats, operations=operations,
                    iterations=iterations, workers=[1, 4, 8], pool_size=4)
    manifest["packages"] = {name: version(name) for name in ("radon", "matplotlib", "numpy")}
    path = output / "manifest.json"

    def save():
        path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    save()
    try:
        seq = sequential.run(output / "secvential.csv", sizes, repeats, sequential.DEFAULT_VARIANTS, operations=operations)
        if any(not row["correct"] or not row["memory_correct"] for row in seq):
            raise AssertionError("Probe secventiale incorecte; verifica CSV-ul brut")
        conc = concurrent.run(output / "concurenta.csv", sizes=sizes, repeats=repeats, iterations=iterations)
        if any(not row["correct"] or not row["memory_correct"] or
               sum(row[key] for key in (*concurrent.ERRORS, "memory_errors")) for row in conc):
            raise AssertionError("Probe concurente incorecte; verifica CSV-ul brut")
        maintainability.run(output / "mentenabilitate.csv")
        cache = cache_checks.run(output / "verificare-cache.json")
        effort_rows = effort.run(output / "efort.csv")
        figures = plots.run(output / "secvential-summary.csv", output / "concurenta-summary.csv",
                            output / "mentenabilitate.csv", output / "grafice")
        _report(output, seq, conc, effort_rows, cache)
        manifest.update(status="completed", completed_utc=datetime.now(timezone.utc).isoformat(),
                        sequential_samples=len(seq), concurrent_samples=len(conc),
                        graphs=[str(figure.relative_to(output)) for figure in figures])
        save()
        print(f"M2 complet: {len(seq)} probe secventiale, {len(conc)} concurente; rezultate: {output}", flush=True)
    except BaseException as error:
        manifest.update(status="failed", error=f"{type(error).__name__}: {error}")
        save()
        raise
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sizes", nargs="+", type=int, default=[100, 1000, 10000, 50000])
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--operations", type=int, default=100)
    parser.add_argument("--iterations", type=int, default=100)
    args = parser.parse_args()
    run(args.output_dir, sizes=tuple(args.sizes), repeats=args.repeats,
        operations=args.operations, iterations=args.iterations)


if __name__ == "__main__":
    main()
