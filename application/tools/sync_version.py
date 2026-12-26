#!/usr/bin/env python3
"""Synchronize the Chromium manifest's derived version from VERSION.txt."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
VERSION_PATH = APP_ROOT / "VERSION.txt"
MANIFEST_PATH = APP_ROOT / "extension" / "manifest.json"
VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:[-.]([0-9A-Za-z.-]+))?\Z")


def expected_values() -> tuple[str, str]:
    version_name = VERSION_PATH.read_text(encoding="utf-8").strip()
    match = VERSION_PATTERN.fullmatch(version_name)
    if not match:
        raise ValueError(f"Unsupported application version: {version_name!r}")
    version = ".".join(match.group(index) for index in range(1, 4))
    return version, version_name


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    version, version_name = expected_values()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    synchronized = (
        manifest.get("version") == version
        and manifest.get("version_name") == version_name
    )
    if args.check:
        if not synchronized:
            print("manifest.json version fields do not match VERSION.txt")
            return 1
        print(f"Version synchronized: {version_name}")
        return 0
    manifest["version"] = version
    manifest["version_name"] = version_name
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Updated manifest.json to {version_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
