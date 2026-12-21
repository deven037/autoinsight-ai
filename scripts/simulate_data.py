"""Generate the project-simulated plant data into data/simulated/ (Topic 1.5).

Usage:
    .\\.venv\\Scripts\\python.exe scripts\\simulate_data.py              # default seed 2015
    .\\.venv\\Scripts\\python.exe scripts\\simulate_data.py --seed 7     # another run

Needs the Azure PdM files (scripts/download_datasets.py). The same seed always
writes identical files. Load them with: scripts/run_pipeline.py --source simulator
"""

from __future__ import annotations

import argparse
import sys

from autoinsight.simulation import plant
from autoinsight.simulation.simulator import SIMULATED_DIR, simulate, write


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=plant.SEED)
    args = parser.parse_args()
    try:
        result = simulate(seed=args.seed)
    except FileNotFoundError as exc:
        print(f"Azure PdM file missing ({exc.filename}). Run scripts/download_datasets.py first.")
        return 1
    for path in write(result, SIMULATED_DIR):
        rows = result.manifest["files"].get(path.name, {}).get("rows")
        print(f"  {path.name:<20} {'' if rows is None else f'{rows:>7,} rows'}")
    print(f"Seed {args.seed}. Injected problems are listed in manifest.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
