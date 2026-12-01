import argparse
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .eligibility import REQUIRED_FIELDS

from .http import HttpClient
from .refresh import refresh, setup


def main():
    parser = argparse.ArgumentParser(description="Maintain the Canadian aerospace internship listings")
    parser.add_argument("command", choices=("setup", "refresh"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        if args.command == "setup":
            setup(root)
        else:
            today = datetime.now(ZoneInfo("America/Toronto")).date()
            state = refresh(root, HttpClient(), today)
            for source, result in state["sources"].items():
                print(f"{source} — {', '.join(result['issues']) if result['issues'] else 'checked'}")
            summary = state["summary"]
            print("Checked employers with no qualifying openings — " +
                  (", ".join(summary["employers_with_no_qualifying_openings"]) or "none"))
            print("Disabled employers — " + (", ".join(summary["sources_not_checked"]) or "none"))
            coverage = summary["source_coverage_by_region"]
            print("Regional source checks (completed/enabled) — " + " · ".join(
                f"{region} {len(record['checked'])}/{len(record['enabled'])}" for region, record in coverage.items()
            ))
            print("Published openings by region — " +
                  (", ".join(f"{code} {count}" for code, count in summary["published_by_region"].items()) or "none"))
            print("Vacancy counts — " + ", ".join(f"{key} {count}" for key, count in summary["counts"].items()))
            withheld = summary["withheld_required_fields"]
            reasons = ", ".join(f"{REQUIRED_FIELDS[key]} {count}" for key, count in withheld["by_field"].items())
            print(f"Withheld for missing required fields — {withheld['total']}" + (f" ({reasons})" if reasons else ""))
            print(f"{len(state['listings'])} listed role(s)")
    except (KeyError, OSError, ValueError) as exc:
        print(f"Internship tracker: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
