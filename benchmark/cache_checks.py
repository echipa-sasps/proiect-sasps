"""Demonstreaza pe SQLite invalidarea locala si limita intre instante."""

import argparse
import json
from pathlib import Path
import tempfile

from catalog.data import create_database
from pattern.cache_proxy import CachedLibraryService
from pattern.service import LibraryService


def run(output: Path) -> dict:
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix="sasps-cache-check-") as directory:
        database = Path(directory) / "cache.db"
        create_database(database, 100)
        cached, external = CachedLibraryService(database), LibraryService(database)
        try:
            initial = cached.get_book(1)
            cached.borrow_book(1)
            local = cached.get_book(1)
            cached.return_book(1)
            restored = cached.get_book(1)
            external.borrow_book(1)
            stale = cached.get_book(1)
            fresh_search = cached.search_by_author("Autor 0001")[0]
            before_clear = cached.cache_metrics()
            cached.clear_cache()
            after_clear = cached.cache_metrics()
            refreshed = cached.get_book(1)
            result = dict(
                local_invalidation_correct=initial.available and not local.available and restored.available,
                external_write_stale_read_demonstrated=stale.available and not external.get_book(1).available,
                delegated_search_is_fresh=not fresh_search.available,
                clear_preserves_counters=all(before_clear[key] == after_clear[key] for key in ("hits", "misses")),
                cleared_entries=after_clear["entries"], refreshed_available=refreshed.available,
                refresh_correct=not refreshed.available,
                limitation="Cache local; external writes require explicit clear_cache or a new instance.",
            )
        finally:
            cached.close()
            external.close()
    if not all(result[key] for key in ("local_invalidation_correct", "external_write_stale_read_demonstrated",
                                       "delegated_search_is_fresh", "clear_preserves_counters", "refresh_correct")):
        raise AssertionError("Verificarea cache-ului nu corespunde contractului")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)


if __name__ == "__main__":
    main()
