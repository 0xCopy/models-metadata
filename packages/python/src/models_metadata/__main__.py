"""models-metadata <listing> [--workflow ID] [--inputs JSON] [--server NAME=URL]...

Prints one JSON line per model and workflow: status, layers, live outputs and the merged profile.
Exits 1 when any run failed.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import resolve_listing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="models-metadata", description=__doc__.splitlines()[2])
    parser.add_argument("listing", help="models listing file or URL")
    parser.add_argument("--workflow", help="run only this workflowId")
    parser.add_argument("--inputs", type=json.loads, default={}, help="workflow inputs as JSON")
    parser.add_argument("--server", action="append", default=[], metavar="NAME=URL",
                        help="replace a source description's server URL")
    args = parser.parse_args(argv)
    servers = dict(item.split("=", 1) for item in args.server)
    failed = False
    for result in resolve_listing(args.listing, workflow=args.workflow, inputs=args.inputs, servers=servers):
        failed = failed or result["status"] != "completed"
        print(json.dumps(result, sort_keys=True))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
