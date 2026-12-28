"""Command-line interface for AmbulanceNow.

Usage:
    python cli.py --example
    python cli.py --area Keffi --equipment advanced --distance 20
    python cli.py --area Abuja --distance 50 --available-only
    python cli.py --interactive
    python cli.py --example --json

Run without arguments to be prompted interactively.

All ambulance data is fictional DEMO data. This tool does not query
any real ambulance service or dispatch system, and a result here
cannot dispatch a real ambulance — in a real emergency, call your
real local emergency number.
"""

from __future__ import annotations

import argparse
import json
import sys

from checker import (
    DEMO_AREAS,
    EQUIPMENT_LABELS,
    EQUIPMENT_LEVELS,
    FIRST_AID_GUIDANCE,
    SearchResult,
    normalise_area,
    normalise_equipment,
    search_ambulances,
)


def _print_result(result: SearchResult) -> None:
    area = result.area or "any area"
    equipment = (EQUIPMENT_LABELS[result.equipment]
                 if result.equipment else "any equipment level")
    print(f"\nCaller area: {area} — {equipment} — within "
          f"{result.max_distance_km:g} km"
          f"{', available only' if result.available_only else ''} "
          "(DEMO data)")
    print("=" * 64)
    if result.dispatch is not None:
        print(f"\nDISPATCH: {result.dispatch.headline}")
    if not result.results:
        print("No DEMO ambulance matches that search.")
    else:
        for item in result.results:
            a = item.ambulance
            print(f"\n[{item.verdict}] {a.unit} {a.name} — {a.area}, "
                  f"{a.distance_km:g} km away, ETA about "
                  f"{item.eta_minutes} min")
            print(f"  Base: {a.base} | Status: {a.status} | "
                  f"Equipment: {EQUIPMENT_LABELS[a.equipment]}")
            print(f"  Score: {item.score:g} — {item.reason}")
        print(f"\n{len(result.available)} of {len(result.results)} "
              f"ambulance(s) in range are available; "
              f"{result.unavailable_in_range} in range are busy or "
              f"off duty; {result.excluded_out_of_range} DEMO "
              f"ambulance(s) are beyond the distance limit"
              f"{'; ' + str(result.excluded_other_area) + ' in other areas' if result.excluded_other_area else ''}"
              f"{'; ' + str(result.excluded_other_equipment) + ' with other equipment' if result.excluded_other_equipment else ''}.")
    print("\nWhat to do while waiting (DEMO guidance — general "
          "information, not medical advice):")
    for tip in FIRST_AID_GUIDANCE:
        print(f"  - {tip}")
    print("\nWhat to remember:")
    for tip in result.advice:
        print(f"  - {tip}")


def _result_json(result: SearchResult) -> dict:
    dispatch = result.dispatch
    return {
        "area": result.area,
        "equipment": result.equipment,
        "equipment_label": (EQUIPMENT_LABELS[result.equipment]
                            if result.equipment else None),
        "max_distance_km": result.max_distance_km,
        "available_only": result.available_only,
        "demo": True,
        "total_in_range": result.total_in_range,
        "available_count": len(result.available),
        "unavailable_in_range": result.unavailable_in_range,
        "excluded_out_of_range": result.excluded_out_of_range,
        "excluded_other_area": result.excluded_other_area,
        "excluded_other_equipment": result.excluded_other_equipment,
        "results": [
            {
                "unit": item.ambulance.unit,
                "name": item.ambulance.name,
                "base": item.ambulance.base,
                "area": item.ambulance.area,
                "distance_km": item.ambulance.distance_km,
                "status": item.ambulance.status,
                "equipment": item.ambulance.equipment,
                "eta_minutes": item.eta_minutes,
                "verdict": item.verdict,
                "score": item.score,
                "reason": item.reason,
                "demo": True,
            }
            for item in result.results
        ],
        "dispatch": (
            {
                "unit": dispatch.unit.unit if dispatch.unit else None,
                "name": dispatch.unit.name if dispatch.unit else None,
                "eta_minutes": dispatch.eta_minutes,
                "headline": dispatch.headline,
                "first_aid": dispatch.first_aid,
            }
            if dispatch is not None else None
        ),
        "advice": result.advice,
    }


def _ask(prompt: str) -> str:
    return input(prompt).strip()


def _interactive() -> SearchResult:
    print("Where is the caller? (DEMO data — fictional ambulances "
          "only)\n")
    for number, area in enumerate(DEMO_AREAS, start=1):
        print(f"  {number}. {area}")
    choice = _ask("Choose a number or type the area (blank for any): ")
    area = None
    if choice:
        mapping = {str(n): a for n, a in enumerate(DEMO_AREAS, start=1)}
        area = mapping.get(choice, choice)
        try:
            area = normalise_area(area)
        except ValueError as exc:
            print(f"Error: {exc}")
            raise SystemExit(2) from exc
    print("\nWhat equipment level is needed?")
    print("  1. Basic life support")
    print("  2. Advanced life support")
    print("  3. Any level")
    choice = _ask("Choose 1, 2 or 3 (or type the level): ").lower()
    mapping = {"1": "basic", "2": "advanced", "3": ""}
    equipment = mapping.get(choice, choice)
    try:
        equipment = normalise_equipment(equipment)
    except ValueError as exc:
        print(f"Error: {exc}")
        raise SystemExit(2) from exc
    distance_text = _ask("Maximum distance in km (e.g. 20): ")
    try:
        distance = float(distance_text)
    except ValueError:
        print(f"Error: maximum distance must be a number, "
              f"got {distance_text!r}.")
        raise SystemExit(2) from None
    available_only = _ask("Available ambulances only? (y/n): ") \
        .lower().startswith("y")
    return search_ambulances(area, equipment, distance,
                             available_only=available_only)


def _example() -> SearchResult:
    """The DEMO example: an advanced ambulance near Keffi, 20 km."""
    return search_ambulances("Keffi", "advanced", 20)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find the nearest available DEMO ambulance and "
                    "its ETA — fictional data for demonstration only."
    )
    parser.add_argument("--area", default=None,
                        help="Caller area: " + ", ".join(DEMO_AREAS))
    parser.add_argument("--equipment", choices=EQUIPMENT_LEVELS,
                        default=None,
                        help="Equipment level needed: basic or advanced")
    parser.add_argument("--distance", type=float, default=50,
                        help="Maximum distance in km (default: 50)")
    parser.add_argument("--available-only", action="store_true",
                        help="List available ambulances only")
    parser.add_argument("--example", action="store_true",
                        help="Run the built-in DEMO example search "
                             "(advanced ambulance near Keffi, 20 km)")
    parser.add_argument("--interactive", action="store_true",
                        help="Enter the search details interactively")
    parser.add_argument("--json", action="store_true",
                        help="Print the result as JSON")
    args = parser.parse_args(argv)

    if args.example:
        result = _example()
    elif args.interactive or len(sys.argv) == 1:
        result = _interactive()
    else:
        try:
            result = search_ambulances(
                args.area,
                args.equipment,
                args.distance,
                available_only=args.available_only,
            )
        except ValueError as exc:
            print(f"Error: {exc}")
            return 2

    if args.json:
        print(json.dumps(_result_json(result), indent=2))
    else:
        _print_result(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
