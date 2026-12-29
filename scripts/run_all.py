"""Run the whole case study end to end: generate -> analyze -> eval -> dashboard."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> None:
    from spendops import analysis, dashboard, evaluate, generator

    generator.main(["--out", str(ROOT / "data")])
    analysis.main()
    evaluate.main()
    dashboard.main()
    print("\nDone. Open dashboard/index.html")


if __name__ == "__main__":
    main()
