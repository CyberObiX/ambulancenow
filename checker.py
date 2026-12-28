"""AmbulanceNow — core search for the nearest available ambulance (DEMO data).

What this tool does:
  1. Searches a built-in DEMO list of fictional ambulances for the
     one nearest to a caller's area.
  2. Filters by equipment level (basic or advanced life support) and
     by availability, and by maximum distance in kilometres.
  3. Estimates an arrival time (ETA) from the demo distance and a
     demo average speed, and builds a dispatch summary: which unit
     to send, its ETA, and what to do while waiting — including
     general first-aid guidance.

What it does NOT do: there is no live ambulance fleet data source
behind this tool, and it does not contact any ambulance service,
hospital, registry or government system. Every ambulance in the
built-in list is fictional and labelled DEMO. A result here cannot
dispatch a real ambulance or confirm that a real one is coming.
In a real emergency, call your real local emergency number.

Ranking (explained in full in ``score_ambulance``):
  score = status base - distance in km
          + 10 if the ambulance carries advanced equipment
  status base: available = 1000, on call = 0, off duty = -1000
  So every available ambulance ranks above every ambulance that is
  on call, and every on-call ambulance ranks above every off-duty
  one; within a status, nearer and better equipped ranks higher.

ETA (explained in full in ``eta_minutes``):
  ETA = 3 minutes dispatch delay
        + distance in km / 45 km/h (DEMO average speed) in minutes
  The 45 km/h average speed and the 3-minute dispatch delay are
  demo figures, not measured traffic data.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Equipment levels and statuses
# ---------------------------------------------------------------------------

EQUIPMENT_LEVELS = ("basic", "advanced")

EQUIPMENT_LABELS = {
    "basic": "Basic life support",
    "advanced": "Advanced life support",
}

# Free-text spellings the user may type, mapped to a canonical key.
EQUIPMENT_ALIASES = {
    "basic": "basic",
    "basic life support": "basic",
    "bls": "basic",
    "advanced": "advanced",
    "advanced life support": "advanced",
    "als": "advanced",
    "any": None,
    "either": None,
    "": None,
}

STATUSES = ("available", "on call", "off duty")

STATUS_LABELS = {
    "available": "Available",
    "on call": "On call",
    "off duty": "Off duty",
}

# DEMO average speed in km/h and fixed dispatch delay in minutes.
# Both are made-up demo figures, not measured traffic data.
DEMO_AVG_SPEED_KMH = 45
DISPATCH_DELAY_MIN = 3

# Ranking bases — see the module docstring for the formula.
_STATUS_BASE = {
    "available": 1000,
    "on call": 0,
    "off duty": -1000,
}

_EQUIPMENT_BONUS = {
    "basic": 0,
    "advanced": 10,
}


def normalise_equipment(value: str | None) -> str | None:
    """Return the canonical equipment key, or None for "any".

    Raises ValueError for anything that is not a recognised
    equipment level.
    """
    cleaned = str(value or "").strip().lower()
    if cleaned in EQUIPMENT_ALIASES:
        return EQUIPMENT_ALIASES[cleaned]
    raise ValueError(
        f"Unknown equipment level: {value!r}. Choose one of: "
        + ", ".join(EQUIPMENT_LEVELS)
        + " (basic or advanced life support), or leave it blank "
        "for any level."
    )


def normalise_area(value: str | None) -> str | None:
    """Return the canonical area name, or None for "any area".

    Matching is case-insensitive and ignores surrounding spaces.
    Raises ValueError for an area that is not in the DEMO list.
    """
    cleaned = str(value or "").strip()
    if not cleaned or cleaned.lower() in ("any", "anywhere", "all"):
        return None
    for area in DEMO_AREAS:
        if area.lower() == cleaned.lower():
            return area
    raise ValueError(
        f"Unknown area: {value!r}. DEMO areas are: "
        + ", ".join(DEMO_AREAS)
        + "."
    )


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Ambulance:
    """One fictional ambulance in the DEMO fleet."""

    unit: str  # unit code, e.g. "AMB-01" (fictional)
    name: str  # always ends with "(DEMO)" — fictional, invented name
    base: str  # fictional depot/station the unit is based at
    area: str  # town/area the fictional unit is placed in
    distance_km: float  # distance from the caller's location (demo)
    status: str  # "available", "on call" or "off duty"
    equipment: str  # "basic" or "advanced"


@dataclass
class AmbulanceResult:
    """One ambulance in range, with its verdict, ETA and score."""

    ambulance: Ambulance
    eta_minutes: int  # estimated arrival time (demo estimate)
    verdict: str  # AVAILABLE / ON CALL / OFF DUTY
    score: float  # ranking score — higher ranks first
    reason: str  # plain-language explanation of the verdict


@dataclass
class DispatchSummary:
    """The dispatch recommendation for one search."""

    unit: Ambulance | None  # best available unit, or None if none
    eta_minutes: int | None  # ETA of that unit, or None if none
    headline: str  # one-line dispatch recommendation
    first_aid: list[str]  # what to do while waiting (DEMO guidance)


@dataclass
class SearchResult:
    """The full result of one ambulance search."""

    area: str | None
    equipment: str | None
    max_distance_km: float
    available_only: bool
    results: list[AmbulanceResult] = field(default_factory=list)
    excluded_out_of_range: int = 0
    excluded_other_area: int = 0
    excluded_other_equipment: int = 0
    unavailable_in_range: int = 0
    dispatch: DispatchSummary | None = None
    advice: list[str] = field(default_factory=list)

    @property
    def available(self) -> list[AmbulanceResult]:
        """Results for ambulances that are actually available."""
        return [r for r in self.results if r.verdict == "AVAILABLE"]

    @property
    def total_in_range(self) -> int:
        return len(self.results)


# ---------------------------------------------------------------------------
# DEMO fleet list (fictional data)
# ---------------------------------------------------------------------------
# *** DEMO DATA — fictional ambulances for demonstration only. ***
# These ambulances do not exist. Their unit codes, names, bases,
# statuses, equipment levels and distances are made up, and they
# must never be treated as a real fleet. The towns (Keffi, Abuja,
# Lafia, Makurdi, Nasarawa) are real places used only to make the
# demo feel concrete; no real ambulance service, hospital or
# emergency organisation in any of them is named here.

DEMO_AMBULANCES: list[Ambulance] = [
    Ambulance(
        unit="AMB-01",
        name="Rapid Response One (DEMO)",
        base="Keffi Central Depot (DEMO)",
        area="Keffi",
        distance_km=3,
        status="available",
        equipment="advanced",
    ),
    Ambulance(
        unit="AMB-02",
        name="Swift Aid Two (DEMO)",
        base="Keffi North Station (DEMO)",
        area="Keffi",
        distance_km=6,
        status="available",
        equipment="basic",
    ),
    Ambulance(
        unit="AMB-03",
        name="LifeLine Three (DEMO)",
        base="Keffi South Station (DEMO)",
        area="Keffi",
        distance_km=11,
        status="on call",
        equipment="advanced",
    ),
    Ambulance(
        unit="AMB-04",
        name="Guardian Four (DEMO)",
        base="Abuja Central Depot (DEMO)",
        area="Abuja",
        distance_km=32,
        status="available",
        equipment="advanced",
    ),
    Ambulance(
        unit="AMB-05",
        name="Mercy Ride Five (DEMO)",
        base="Abuja East Station (DEMO)",
        area="Abuja",
        distance_km=40,
        status="available",
        equipment="basic",
    ),
    Ambulance(
        unit="AMB-06",
        name="Hope Runner Six (DEMO)",
        base="Abuja West Station (DEMO)",
        area="Abuja",
        distance_km=48,
        status="off duty",
        equipment="advanced",
    ),
    Ambulance(
        unit="AMB-07",
        name="Care Carrier Seven (DEMO)",
        base="Lafia Central Depot (DEMO)",
        area="Lafia",
        distance_km=65,
        status="available",
        equipment="basic",
    ),
    Ambulance(
        unit="AMB-08",
        name="Rescue Rider Eight (DEMO)",
        base="Lafia North Station (DEMO)",
        area="Lafia",
        distance_km=72,
        status="on call",
        equipment="basic",
    ),
    Ambulance(
        unit="AMB-09",
        name="Safe Haven Nine (DEMO)",
        base="Makurdi Central Depot (DEMO)",
        area="Makurdi",
        distance_km=118,
        status="available",
        equipment="advanced",
    ),
    Ambulance(
        unit="AMB-10",
        name="Dawn Patrol Ten (DEMO)",
        base="Nasarawa Town Station (DEMO)",
        area="Nasarawa",
        distance_km=25,
        status="off duty",
        equipment="basic",
    ),
]

# DEMO areas, in the order they are offered to the caller.
DEMO_AREAS: tuple[str, ...] = (
    "Keffi",
    "Abuja",
    "Lafia",
    "Makurdi",
    "Nasarawa",
)

# General first-aid guidance shown while waiting for an ambulance.
# This is general information for a demonstration, not medical
# advice for a specific patient. In a real emergency, follow the
# instructions of the emergency operator on the phone.
FIRST_AID_GUIDANCE: list[str] = [
    "Stay calm and stay with the patient. Do not leave them alone.",
    "Keep the patient still. Do not move them unless they are in "
    "immediate danger — moving someone with a possible spinal "
    "injury can make it worse.",
    "If there is bleeding, press a clean cloth firmly on the wound "
    "and keep pressing until help arrives.",
    "Keep the patient's airway clear. If they are unconscious but "
    "breathing, roll them gently onto their side.",
    "Do not give the patient food or drink, and do not give any "
    "medicine unless a medical professional tells you to.",
    "Note when the symptoms started and what happened — the crew "
    "will ask.",
    "Send someone to the road to meet the ambulance and guide it "
    "in, and clear a path to the patient.",
    "Keep a phone free and charged so the crew can reach you.",
]


def eta_minutes(distance_km: float,
                speed_kmh: float = DEMO_AVG_SPEED_KMH) -> int:
    """Estimated arrival time in whole minutes.

    ETA = dispatch delay + travel time at the DEMO average speed.
    The speed (45 km/h) and the 3-minute dispatch delay are demo
    figures; they do not account for traffic, road conditions or
    how long the journey actually takes.
    """
    if speed_kmh <= 0:
        raise ValueError("Average speed must be above zero.")
    travel = distance_km / speed_kmh * 60
    return int(round(DISPATCH_DELAY_MIN + travel))


def verdict_for(ambulance: Ambulance) -> tuple[str, str]:
    """Return (verdict, reason) for one ambulance.

    AVAILABLE — the unit is free to be dispatched now.
    ON CALL — the unit is busy on another call and cannot be sent.
    OFF DUTY — the unit is not in service.
    """
    if ambulance.status == "available":
        return "AVAILABLE", (
            f"{ambulance.unit} {ambulance.name} is available "
            f"(DEMO data) and can be dispatched now."
        )
    if ambulance.status == "on call":
        return "ON CALL", (
            f"{ambulance.unit} {ambulance.name} is busy on another "
            "call (DEMO data) and cannot be dispatched right now."
        )
    return "OFF DUTY", (
        f"{ambulance.unit} {ambulance.name} is off duty "
        "(DEMO data) and not in service."
    )


def score_ambulance(ambulance: Ambulance) -> float:
    """Ranking score — higher ranks first.

    score = status base - distance in km
            + 10 if the ambulance carries advanced equipment
    status base: available = 1000, on call = 0, off duty = -1000.
    Every available ambulance therefore ranks above every
    on-call one, and every on-call one above every off-duty one;
    within a status, nearer and better equipped ranks higher.
    """
    return (
        _STATUS_BASE[ambulance.status]
        - ambulance.distance_km
        + _EQUIPMENT_BONUS[ambulance.equipment]
    )


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------


def search_ambulances(area: str | None = None,
                      equipment: str | None = None,
                      max_distance_km: float = 50,
                      available_only: bool = False) -> SearchResult:
    """Search the DEMO fleet for the nearest ambulance.

    ``area`` limits the search to one DEMO area (None means every
    area). ``equipment`` is "basic", "advanced" or None for any
    level (aliases such as "BLS", "ALS" and "any" are accepted).
    ``max_distance_km`` must be zero or more. With
    ``available_only`` set, ambulances that are on call or off duty
    are counted, not listed. Results are ranked best first:
    available first, then nearest and best equipped.

    Raises ValueError for an unknown area, an unknown equipment
    level or a negative distance.
    """
    area_key = normalise_area(area)
    equipment_key = normalise_equipment(equipment)
    try:
        max_distance = float(max_distance_km)
    except (TypeError, ValueError):
        raise ValueError(
            f"Maximum distance must be a number, got {max_distance_km!r}."
        ) from None
    if max_distance < 0:
        raise ValueError(
            f"Maximum distance cannot be negative, got {max_distance_km!r}."
        )

    results: list[AmbulanceResult] = []
    excluded_out_of_range = 0
    excluded_other_area = 0
    excluded_other_equipment = 0
    unavailable_in_range = 0
    for ambulance in DEMO_AMBULANCES:
        if area_key is not None and ambulance.area != area_key:
            excluded_other_area += 1
            continue
        if (equipment_key is not None
                and ambulance.equipment != equipment_key):
            excluded_other_equipment += 1
            continue
        if ambulance.distance_km > max_distance:
            excluded_out_of_range += 1
            continue
        if available_only and ambulance.status != "available":
            unavailable_in_range += 1
            continue
        if ambulance.status != "available":
            unavailable_in_range += 1
        verdict, reason = verdict_for(ambulance)
        results.append(AmbulanceResult(
            ambulance=ambulance,
            eta_minutes=eta_minutes(ambulance.distance_km),
            verdict=verdict,
            score=score_ambulance(ambulance),
            reason=reason,
        ))

    # Rank: highest score first; ties break on shorter distance.
    results.sort(key=lambda r: (-r.score, r.ambulance.distance_km))

    dispatch = _dispatch_summary(results)
    return SearchResult(
        area=area_key,
        equipment=equipment_key,
        max_distance_km=max_distance,
        available_only=available_only,
        results=results,
        excluded_out_of_range=excluded_out_of_range,
        excluded_other_area=excluded_other_area,
        excluded_other_equipment=excluded_other_equipment,
        unavailable_in_range=unavailable_in_range,
        dispatch=dispatch,
        advice=_advice(results),
    )


def _dispatch_summary(results: list[AmbulanceResult]) -> DispatchSummary:
    """Build the dispatch recommendation from the ranked results."""
    available = [r for r in results if r.verdict == "AVAILABLE"]
    if not available:
        return DispatchSummary(
            unit=None,
            eta_minutes=None,
            headline=(
                "No DEMO ambulance is available in range. This is "
                "DEMO data — in a real emergency, call your real "
                "local emergency number now."
            ),
            first_aid=list(FIRST_AID_GUIDANCE),
        )
    best = available[0]
    unit = best.ambulance
    return DispatchSummary(
        unit=unit,
        eta_minutes=best.eta_minutes,
        headline=(
            f"Dispatch {unit.unit} {unit.name} from "
            f"{unit.base} — estimated arrival in about "
            f"{best.eta_minutes} minutes "
            f"({unit.distance_km:g} km at the DEMO average speed "
            f"of {DEMO_AVG_SPEED_KMH} km/h). DEMO data only — "
            "this does not dispatch a real ambulance."
        ),
        first_aid=list(FIRST_AID_GUIDANCE),
    )


def _advice(results: list[AmbulanceResult]) -> list[str]:
    base = [
        "This is DEMO data — these ambulances are fictional and the "
        "distances, statuses and ETAs are made up. It cannot dispatch "
        "a real ambulance.",
        "In a real emergency, call your real local emergency number "
        "and follow the operator's instructions.",
        "If no ambulance is available, widen the distance, try "
        "another equipment level, or call the nearest hospital "
        "directly.",
    ]
    if not results:
        return [
            "No DEMO ambulance matches that search. Try a larger "
            "maximum distance, another area, or any equipment level.",
        ] + base
    if not any(r.verdict == "AVAILABLE" for r in results):
        return [
            "No DEMO ambulance in range is available. The nearest "
            "units are busy or off duty — widen the distance or "
            "check again later.",
        ] + base
    return base
