"""Run the whole case study end to end: generate -> analyze -> eval -> dashboard."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(module: str) -> None:
    print(f"\n=== python -m {module} ===")
    subprocess.run([sys.executable, "-m", module], cwd=ROOT, check=True)


if __name__ == "__main__":
    run("spendops.generator")
    run("spendops.analysis")
    run("spendops.evaluate")
    run("spendops.dashboard")
    print("\nDone. Open dashboard/index.html")
