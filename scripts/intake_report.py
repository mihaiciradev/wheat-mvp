"""Prepare a Phase 1 intake report. Original photographs are not modified.

init     writes manifest.json with empty measurement fields for files already in a folder
report   reads that manifest and writes a contact sheet plus a suitability report
"""

import argparse
import sys
from pathlib import Path

from wheat_vision.intake import (
    IntakeError,
    init_manifest,
    inspect_session,
    render_markdown,
    write_contact_sheet,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="create manifest.json without moving any image")
    init.add_argument("session", type=Path)

    report = commands.add_parser("report", help="inspect a session and write the review files")
    report.add_argument("session", type=Path)
    report.add_argument(
        "--out",
        type=Path,
        help="report directory (default: datasets/derived/intake/<session>)",
    )

    args = parser.parse_args()
    try:
        if args.command == "init":
            path = init_manifest(args.session)
            print(f"Wrote {path}")
            return 0
        session = args.session
        destination = args.out or Path("datasets/derived/intake") / session.name
        result = inspect_session(session)
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "report.json").write_text(result.to_json())
        (destination / "report.md").write_text(render_markdown(result))
        write_contact_sheet(result, session, destination / "contact-sheet.jpg")
    except IntakeError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Wrote {destination / 'report.md'}")
    print(f"Wrote {destination / 'contact-sheet.jpg'}")
    for image in result.images:
        print(f"{image.id}: {image.suitability}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
