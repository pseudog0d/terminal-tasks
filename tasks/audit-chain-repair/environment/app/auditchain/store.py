"""Ledger directory layout: config, segment files, manifest and anchors."""

import json
import os
import re
from pathlib import Path

from .canonical import canonical_bytes

CONFIG = "config.json"
MANIFEST = "MANIFEST.json"
ANCHORS = "anchors.log"
SEGMENT_PATTERN = re.compile(r"^segment-(\d{6})\.jsonl$")


class LedgerError(Exception):
    """The ledger directory or the input cannot be used at all."""


def segment_name(number: int) -> str:
    return f"segment-{number:06d}.jsonl"


def load_config(ledger: Path) -> dict:
    path = ledger / CONFIG
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise LedgerError(f"{path} not found") from None
    except json.JSONDecodeError as exc:
        raise LedgerError(f"{path} is not valid JSON: {exc}") from None
    size = config.get("segment_size") if isinstance(config, dict) else None
    if not isinstance(size, int) or isinstance(size, bool) or size < 1:
        raise LedgerError(f"{path}: segment_size must be a positive integer")
    return config


def list_segments(ledger: Path) -> list:
    """(number, path) for every segment file, in segment order."""
    if not ledger.is_dir():
        raise LedgerError(f"{ledger} is not a directory")
    found = []
    for entry in ledger.iterdir():
        match = SEGMENT_PATTERN.match(entry.name)
        if match:
            found.append((int(match.group(1)), entry))
    return sorted(found)


def read_lines(path: Path) -> list:
    """The lines of a file without their terminating newlines."""
    with open(path, encoding="utf-8", newline="") as handle:
        lines = handle.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def read_records(path: Path) -> list:
    return [json.loads(line) for line in read_lines(path)]


def append_record(path: Path, record: dict) -> None:
    with open(path, "ab") as handle:
        handle.write(canonical_bytes(record) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())


def read_manifest(ledger: Path) -> list:
    path = ledger / MANIFEST
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["segments"]


def write_manifest(ledger: Path, segments: list) -> None:
    staging = ledger / (MANIFEST + ".tmp")
    staging.write_bytes(canonical_bytes({"segments": segments}) + b"\n")
    os.replace(staging, ledger / MANIFEST)


def read_anchors(ledger: Path) -> list:
    path = ledger / ANCHORS
    if not path.exists():
        return []
    anchors = []
    for line in read_lines(path):
        seq, digest = line.split(" ")
        anchors.append((int(seq), digest))
    return anchors


def append_anchor(ledger: Path, seq: int, digest: str) -> None:
    with open(ledger / ANCHORS, "a", encoding="utf-8", newline="") as handle:
        handle.write(f"{seq} {digest}\n")
