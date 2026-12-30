"""Command line: ``python -m zaldi`` (terminal chat) and ``python -m zaldi ingest`` (rebuild the product index),
``python -m zaldi migrate`` (copy SQLite data into Postgres), ``python -m zaldi evals [retrieval|redteam|agent|all] [--write]``,
``python -m zaldi import-images <folder>`` (link photos named after product codes),
and ``python -m zaldi demo-data <per category>`` (made-up products to try the shop at a realistic size; ``--remove`` deletes them)."""
import sys

from zaldi.db import init_db
from zaldi.services.chat_service import handle_query


def chat() -> None:
    init_db()
    print("Welcome to Zaldi! Type 'exit' to quit.")
    while (message := input("\nYou: ").strip()).lower() != "exit":
        if not message:
            continue
        try:
            result = handle_query(message, session_id="terminal")
            print(f"Zaldi ({result['type']}): {result['response']}")
        except Exception as exc:
            print(f"An error occurred: {exc}")


def main() -> None:
    if sys.argv[1:2] == ["ingest"]:
        from zaldi.search.ingest import ingest

        print(f"Indexed {ingest()} products.")
    elif sys.argv[1:2] == ["demo-data"]:
        from zaldi.db import demo_catalogue

        init_db()
        if "--remove" in sys.argv:
            print(f"Removed {demo_catalogue.remove()} demo products.")
        elif len(sys.argv) > 2 and sys.argv[2].isdigit() and 1 <= int(sys.argv[2]) <= demo_catalogue.MAX_PER_CATEGORY:
            print(f"Added {demo_catalogue.load(int(sys.argv[2]))} demo products. Now run: python -m zaldi ingest")
        else:
            sys.exit(f"usage: python -m zaldi demo-data <1-{demo_catalogue.MAX_PER_CATEGORY} per category> | --remove")
    elif sys.argv[1:2] == ["migrate"]:
        from zaldi.db.migrate import migrate_all
        from zaldi.errors import ValidationError

        try:
            report = migrate_all(replace="--replace" in sys.argv)
        except ValidationError as exc:
            sys.exit(str(exc))
        for store, tables in report.items():
            print(f"{store}: " + (", ".join(f"{t} {n}" for t, n in tables.items()) or "no data found"))
        print("Done. Search vectors rebuild on the first search. The SQLite files were not changed.")
    elif sys.argv[1:2] == ["evals"]:
        from zaldi.evals.runner import main as run_evals

        sys.exit(run_evals(sys.argv[2:]))
    elif sys.argv[1:2] == ["import-images"]:
        from pathlib import Path

        from zaldi.errors import ValidationError
        from zaldi.services.product_images import import_folder

        init_db()
        try:
            report = import_folder(Path(sys.argv[2])) if len(sys.argv) > 2 else None
        except ValidationError as exc:
            sys.exit(str(exc))
        if report is None:
            sys.exit("usage: python -m zaldi import-images <folder with files named like P001.jpg>")
        print(f"Linked {len(report['linked'])} photos.")
        for name, why in report["rejected"]:
            print(f"  skipped {name}: {why}")
        if report["unmatched"]:
            print(f"  no product with that code: {', '.join(report['unmatched'])}")
        print(f"{len(report['without_photo'])} products still have no photo.")
    else:
        chat()


if __name__ == "__main__":
    main()
