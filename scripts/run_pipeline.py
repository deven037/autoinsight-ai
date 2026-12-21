"""Load the source files into raw, core and ml, and print a data quality report.

Usage:
    .\\.venv\\Scripts\\python.exe scripts\\run_pipeline.py                     # all sources
    .\\.venv\\Scripts\\python.exe scripts\\run_pipeline.py --source ai4i       # one source

Safe to run again: each run replaces that source's rows instead of adding to them.
Needs the files from scripts/download_datasets.py and scripts/simulate_data.py,
and all migrations applied. Order with --source all: azure_pdm, ai4i, simulator.
Exit code 0 on success, 1 on any problem (a failed source changes nothing).
"""

from __future__ import annotations

import argparse
import logging
import sys
import time

from sqlalchemy.exc import DBAPIError, OperationalError

from autoinsight.config import ConfigError
from autoinsight.db import get_engine
from autoinsight.ingestion.pipeline import PipelineError, format_report, run_source
from autoinsight.ingestion.sources import SOURCES
from autoinsight.ingestion.validate import SourceFormatError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", choices=[*SOURCES, "all"], default="all")
    parser.add_argument("-v", "--verbose", action="store_true", help="show progress messages")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    sources = list(SOURCES) if args.source == "all" else [args.source]
    try:
        engine = get_engine()
        for source in sources:
            print(f"Loading {source} ...", flush=True)
            started = time.perf_counter()
            summary = run_source(engine, source)
            print(format_report(summary))
            print(f"({time.perf_counter() - started:.0f} s)\n", flush=True)
    except ConfigError as exc:
        print(f"Configuration problem: {exc}")
        return 1
    except OperationalError as exc:
        print(f"Could not connect to the database: {exc.orig}")
        return 1
    except FileNotFoundError as exc:
        print(f"Source file missing ({exc.filename}). Run scripts/download_datasets.py "
              "and scripts/simulate_data.py first.")
        return 1
    except (SourceFormatError, PipelineError) as exc:
        print(f"Load failed, nothing changed: {exc}")
        return 1
    except DBAPIError as exc:
        print(f"Load failed, rolled back. PostgreSQL said:\n  {exc.orig}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
