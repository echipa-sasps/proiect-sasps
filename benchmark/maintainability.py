"""Raport Radon reproductibil: module, mostenire efectiva si infrastructura."""

import argparse
import ast
import csv
from importlib.metadata import version
import json
from pathlib import Path
from statistics import mean
import textwrap

from benchmark.metadata import capture


SOURCES = ("antipattern/catalog.py", "pattern/repository.py", "pattern/service.py", "pattern/connections.py")


def effective_class(source: str, name: str) -> str:
    """Include metodele mostenite, folosind override-ul final; exclude N+1 in JOIN.

    Pastreaza textul original al metodelor, inclusiv comentariile si decoratorii.
    Rezultatul este o sursa de analiza, fara modificarea aplicatiei.
    """
    classes = {node.name: node for node in ast.parse(source).body if isinstance(node, ast.ClassDef)}

    def methods(class_name):
        node = classes[class_name]
        result = {}
        for base in node.bases:
            if isinstance(base, ast.Name) and base.id in classes:
                result.update(methods(base.id))
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # Settere/proprietati cu acelasi nume pastreaza ambele definitii.
                kind = "setter" if any(isinstance(d, ast.Attribute) and d.attr == "setter"
                                       for d in item.decorator_list) else "method"
                result[item.name, kind] = item
        return result

    lines = source.splitlines(keepends=True)
    body = []
    for node in methods(name).values():
        start = min([node.lineno, *(decorator.lineno for decorator in node.decorator_list)]) - 1
        body.append(textwrap.indent(textwrap.dedent("".join(lines[start:node.end_lineno])), "    "))
    return f"class {name}:\n" + "\n".join(body)


def analyze(source: str) -> dict:
    # Importul intarziat permite rularea suitei de baza fara dependente de analiza.
    from radon.complexity import cc_rank, cc_visit
    from radon.metrics import mi_rank, mi_visit
    from radon.raw import analyze as raw_analyze
    from radon.visitors import Class, Function

    blocks = cc_visit(source)
    functions = [block for block in blocks if isinstance(block, Function)]
    details = [dict(name=f"{block.classname}.{block.name}" if block.classname else block.name,
                    line=block.lineno, complexity=block.complexity, rank=cc_rank(block.complexity))
               for block in functions]
    maintainability = mi_visit(source, multi=True)
    return dict(raw=raw_analyze(source)._asdict(), classes=sum(isinstance(block, Class) for block in blocks),
                functions=len(functions), cc_mean=mean(block.complexity for block in functions) if functions else 0,
                cc_max=max((block.complexity for block in functions), default=0),
                maintainability_index=maintainability, mi_rank=mi_rank(maintainability), functions_detail=details)


def run(output: Path) -> dict:
    output = Path(output)
    if output.suffix != ".csv":
        raise ValueError("Iesirea trebuie sa fie un fisier .csv")
    json_path = output.with_suffix(".json")
    for path in (output, json_path):
        if path.exists():
            raise FileExistsError(f"Rezultatele existente sunt protejate: {path}")
    root = Path(__file__).resolve().parents[1]
    sources = {name: (root / name).read_text(encoding="utf-8") for name in SOURCES}
    scopes = {name: ("module", source) for name, source in sources.items()}
    scopes["monolith_join_effective"] = ("effective_class", effective_class(sources[SOURCES[0]], "AntiPatternJoinCatalog"))
    scopes["repository_facade_core"] = ("effective_classes", "\n\n".join((
        effective_class(sources[SOURCES[1]], "BookRepository"),
        effective_class(sources[SOURCES[2]], "LibraryService"),
    )))
    scopes["layered_with_connection_infrastructure"] = ("modules_combined", "\n\n".join(sources[name] for name in SOURCES[1:]))
    metadata = capture([*SOURCES, "benchmark/maintainability.py", "benchmark/metadata.py"])
    metadata.update(radon=version("radon"), scope_notes={
        "modules": "original file source; shared connections reported separately",
        "monolith_join_effective": "inherited methods with final JOIN override; no unused N+1 list method",
        "repository_facade_core": "effective BookRepository and LibraryService; provider is a separate dependency",
        "layered_with_connection_infrastructure": "all three modules, including Singleton/Pool and protocols",
        "mi": "Radon mi_visit with multi=True; combined MI recomputed, never averaged across files",
        "cc": "functions/methods counted once; class average blocks excluded from CC aggregates",
        "limitation": "more lifecycle/concurrency features in layered infrastructure; not equal functionality to M1 monolith",
    })
    reports = {name: dict(kind=kind, source=source, **analyze(source)) for name, (kind, source) in scopes.items()}
    rows = [dict(scope=name, scope_kind=report["kind"], **report["raw"], classes=report["classes"],
                 functions=report["functions"], cc_mean=report["cc_mean"], cc_max=report["cc_max"],
                 maintainability_index=report["maintainability_index"], mi_rank=report["mi_rank"])
            for name, report in reports.items()]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    result = dict(metadata=metadata, scopes=reports)
    with json_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output)
    print(f"Metrici Radon: {args.output}")


if __name__ == "__main__":
    main()
