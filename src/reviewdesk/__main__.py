# Code written by Claude (AI). Idea and direction: Rubaiya.
"""Start the app on this computer with the command review-desk."""

from __future__ import annotations

import argparse

from reviewdesk.web import create_app


def main() -> None:
    """Read the options and start the local server."""
    parser = argparse.ArgumentParser(prog="review-desk", description="Start Invoice Review Desk.")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", help="database file (default: review_desk.sqlite3 in this folder)")
    options = parser.parse_args()
    # 127.0.0.1 means only this computer can open it. There is no login, so that matters.
    create_app(options.db).run(host="127.0.0.1", port=options.port)


if __name__ == "__main__":
    main()
