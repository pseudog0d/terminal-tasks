"""Command line entry point: auditchain ship | verify | report."""

import argparse
import sys

from . import __version__, report, shipper, verifier
from .store import LedgerError

EXIT_ERROR = 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="auditchain",
        description="Ship PostgreSQL audit events into a tamper-evident ledger.",
    )
    parser.add_argument("--version", action="version", version=f"auditchain {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    ship = commands.add_parser("ship", help="append exported events to a ledger")
    ship.add_argument("--input", required=True, help="exporter output, one JSON event per line")
    ship.add_argument("--ledger", required=True, help="ledger directory (holds config.json)")

    verify = commands.add_parser("verify", help="check a ledger for tampering")
    verify.add_argument("--ledger", required=True, help="ledger directory")

    logins = commands.add_parser("report", help="per-user login counts for a time window")
    logins.add_argument("--ledger", required=True, help="ledger directory")
    logins.add_argument("--since", required=True, help="start of the window (inclusive)")
    logins.add_argument("--until", required=True, help="end of the window (exclusive)")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "ship":
            return shipper.run(args.input, args.ledger)
        if args.command == "verify":
            return verifier.run(args.ledger)
        return report.run(args.ledger, args.since, args.until)
    except LedgerError as exc:
        print(f"auditchain: {exc}", file=sys.stderr)
        return EXIT_ERROR
