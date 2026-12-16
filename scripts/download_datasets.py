"""Download the public datasets into data/external/ and verify them.

Usage:
    .\\.venv\\Scripts\\python.exe scripts\\download_datasets.py

Each file is checked against a fixed SHA-256 checksum, so we know we have
exactly the data documented in data/README.md. A file that is already
present and correct is not downloaded again. A mismatch is an error: the
source has changed, and data/README.md must be reviewed before use.

Sources and licences: data/README.md and docs/04_dataset_research.md.
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXTERNAL_DIR = PROJECT_ROOT / "data" / "external"

AZURE_BASE = (
    "https://media.githubusercontent.com/media/microsoft/SQL-Server-R-Services-Samples/"
    "master/PredictiveMaintenanceModelingGuide/Data/"
)


@dataclass(frozen=True)
class DataFile:
    """One file to download. ``zip_member`` is set when the URL is a zip."""

    url: str
    target: Path
    sha256: str
    zip_member: str | None = None


FILES = [
    # AI4I 2020, UCI #601, CC BY 4.0. Checksum is of the extracted CSV,
    # taken from the first download on 2026-12-16 (UCI publishes none).
    DataFile(
        url="https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip",
        target=EXTERNAL_DIR / "ai4i2020" / "ai4i2020.csv",
        sha256="dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e",
        zip_member="ai4i2020.csv",
    ),
    # Azure PdM, Microsoft's copy (1,000 machines), CC BY 4.0. Checksums are
    # the Git LFS object ids published in Microsoft's repository.
    DataFile(
        url=AZURE_BASE + "machines.csv",
        target=EXTERNAL_DIR / "azure_pdm" / "machines.csv",
        sha256="d70736718dc48e90e42844c1f3a003dc332b5d40281a500b4ab1998eb05cb9bc",
    ),
    DataFile(
        url=AZURE_BASE + "errors.csv",
        target=EXTERNAL_DIR / "azure_pdm" / "errors.csv",
        sha256="f5817af3744ababd6af34802356f5698fc6755bba6c6ef2f93a162b5b9205ea0",
    ),
    DataFile(
        url=AZURE_BASE + "failures.csv",
        target=EXTERNAL_DIR / "azure_pdm" / "failures.csv",
        sha256="766ed7bf720510b88fdf4921903690513b836e710644a7e33fd4ed81513bf1d3",
    ),
    DataFile(
        url=AZURE_BASE + "maint.csv",
        target=EXTERNAL_DIR / "azure_pdm" / "maint.csv",
        sha256="e31a46a60c4eea067d694ef20651a453f1eae534d5ea731dd1028db9c9109582",
    ),
    DataFile(
        url=AZURE_BASE + "telemetry.csv",  # about 810 MB
        target=EXTERNAL_DIR / "azure_pdm" / "telemetry.csv",
        sha256="7875052585c3a1f2ad8179963e00dd177da79153a6603a3b8e1d18d0120ce3d0",
    ),
]


def sha256_of(path: Path) -> str:
    """Return the SHA-256 of a file, read in chunks so large files fit in memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(item: DataFile) -> None:
    """Download one file (extracting it from a zip if needed) to its target."""
    item.target.parent.mkdir(parents=True, exist_ok=True)
    download_path = item.target.with_suffix(".zip" if item.zip_member else ".part")
    urllib.request.urlretrieve(item.url, download_path)
    if item.zip_member:
        with zipfile.ZipFile(download_path) as archive:
            # Extract only the expected member, by name, to the target path.
            item.target.write_bytes(archive.read(item.zip_member))
        download_path.unlink()
    else:
        download_path.replace(item.target)


def main() -> int:
    failed = False
    for item in FILES:
        name = item.target.relative_to(PROJECT_ROOT)
        if item.target.exists() and sha256_of(item.target) == item.sha256:
            print(f"OK (already present)  {name}")
            continue
        print(f"Downloading           {name} ...", flush=True)
        try:
            fetch(item)
        except OSError as exc:  # network errors, disk errors
            print(f"FAILED                {name}: {exc}")
            failed = True
            continue
        if sha256_of(item.target) == item.sha256:
            print(f"OK (downloaded)       {name}")
        else:
            print(f"CHECKSUM MISMATCH     {name}: the source has changed; review before use")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
