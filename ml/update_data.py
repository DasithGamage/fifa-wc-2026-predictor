"""Download the latest international results dataset.

Usage:
    python -m ml.update_data
"""
import sys

import requests

from ml.config import RAW_RESULTS_PATH, RESULTS_CSV_URL


def update_data() -> None:
    print(f"Downloading dataset from {RESULTS_CSV_URL} ...")
    resp = requests.get(RESULTS_CSV_URL, timeout=60)
    resp.raise_for_status()
    RAW_RESULTS_PATH.write_bytes(resp.content)
    print(f"Saved {len(resp.content):,} bytes to {RAW_RESULTS_PATH}")


if __name__ == "__main__":
    try:
        update_data()
    except Exception as exc:  # pragma: no cover
        print(f"Failed to update data: {exc}", file=sys.stderr)
        sys.exit(1)
