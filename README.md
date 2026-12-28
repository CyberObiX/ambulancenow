# AmbulanceNow

A small tool that helps a caller in an emergency find the nearest
available ambulance, with a live-style ETA and a dispatch summary —
before they waste time phoning service after service.

## The problem

There is no single number to call that reliably sends an ambulance.
In an emergency, families often phone around asking the same
question — "Can you send an ambulance?" — losing precious minutes
while a patient waits.

This tool shows how such a search would work: pick the caller's
area, the equipment level needed (basic or advanced life support)
and how far the ambulance may travel, and it ranks the ambulances
in range with a clear verdict for each — AVAILABLE, ON CALL, or
OFF DUTY — estimates an arrival time, and builds a dispatch
summary: which unit to send, its ETA, and what to do while waiting,
including general first-aid guidance.

## What it checks

| Check | Why it matters |
| --- | --- |
| Caller area | Only ambulances in the caller's area are listed (or every area, if none is picked); the rest are counted, not hidden silently |
| Equipment level | Basic or advanced life support — only ambulances carrying the level needed are listed |
| Availability | Available ambulances rank first; on-call and off-duty units are listed with their verdict, not presented as sendable |
| Distance | Only ambulances within the maximum distance are listed; the rest are counted, not hidden silently |
| ETA | Estimated arrival time from the demo distance and a demo average speed of 45 km/h, plus a 3-minute dispatch delay |

Ranking is transparent: **score = status base − distance in km**,
plus 10 when the ambulance carries advanced equipment. Status
base: available = 1000, on call = 0, off duty = −1000. So every
available ambulance ranks above every on-call one, and every
on-call one above every off-duty one; within a status, nearer and
better equipped ranks higher.

Verdicts:

- **AVAILABLE** — the unit is free to be dispatched now.
- **ON CALL** — the unit is busy on another call and cannot be
  sent right now.
- **OFF DUTY** — the unit is not in service.

ETA: **ETA = 3 minutes dispatch delay + distance ÷ 45 km/h**.
The 45 km/h average speed and the 3-minute dispatch delay are
demo figures, not measured traffic data.

## Install

No dependencies — Python 3.10+ standard library only.

```bash
git clone https://github.com/CyberObiX/ambulancenow.git
cd ambulancenow
```

## Run

**Command line — the built-in DEMO example (advanced ambulance near Keffi, within 20 km):**

```bash
python cli.py --example
```

**Command line — your own search:**

```bash
python cli.py --area Keffi --equipment advanced --distance 20
python cli.py --area Abuja --distance 50 --available-only
python cli.py --area Lafia --equipment basic --distance 100
```

**Command line — interactive (prompts for everything):**

```bash
python cli.py
```

**Command line — JSON output:**

```bash
python cli.py --example --json
```

**Web UI:**

```bash
python app.py
# open http://127.0.0.1:8014
```

## Example

```bash
$ python cli.py --example

Caller area: Keffi — Advanced life support — within 20 km (DEMO data)
================================================================

DISPATCH: Dispatch AMB-01 Rapid Response One (DEMO) from Keffi Central Depot (DEMO) — estimated arrival in about 7 minutes (3 km at the DEMO average speed of 45 km/h). DEMO data only — this does not dispatch a real ambulance.

[AVAILABLE] AMB-01 Rapid Response One (DEMO) — Keffi, 3 km away, ETA about 7 min
  Base: Keffi Central Depot (DEMO) | Status: available | Equipment: Advanced life support
  Score: 1007 — AMB-01 Rapid Response One (DEMO) is available (DEMO data) and can be dispatched now.

[ON CALL] AMB-03 LifeLine Three (DEMO) — Keffi, 11 km away, ETA about 18 min
  Base: Keffi South Station (DEMO) | Status: on call | Equipment: Advanced life support
  Score: -1 — AMB-03 LifeLine Three (DEMO) is busy on another call (DEMO data) and cannot be dispatched right now.

1 of 2 ambulance(s) in range are available; 1 in range are busy or off duty; 0 DEMO ambulance(s) are beyond the distance limit; 7 in other areas; 1 with other equipment.

What to do while waiting (DEMO guidance — general information, not medical advice):
  - Stay calm and stay with the patient. Do not leave them alone.
  - Keep the patient still. Do not move them unless they are in immediate danger — moving someone with a possible spinal injury can make it worse.
  - If there is bleeding, press a clean cloth firmly on the wound and keep pressing until help arrives.
  - Keep the patient's airway clear. If they are unconscious but breathing, roll them gently onto their side.
  - Do not give the patient food or drink, and do not give any medicine unless a medical professional tells you to.
  - Note when the symptoms started and what happened — the crew will ask.
  - Send someone to the road to meet the ambulance and guide it in, and clear a path to the patient.
  - Keep a phone free and charged so the crew can reach you.

What to remember:
  - This is DEMO data — these ambulances are fictional and the distances, statuses and ETAs are made up. It cannot dispatch a real ambulance.
  - In a real emergency, call your real local emergency number and follow the operator's instructions.
  - If no ambulance is available, widen the distance, try another equipment level, or call the nearest hospital directly.
```

All ambulance names, unit codes, bases, statuses, distances and
ETAs in the examples are fictional DEMO data. No real ambulance
service, hospital, emergency organisation or person is named.

## Project structure

```
ambulancenow/
├── checker.py             # search engine (all logic lives here)
├── cli.py                 # command-line interface
├── app.py                 # web UI (stdlib http.server, port 8014)
├── tests/
│   └── test_checker.py
├── requirements.txt       # empty — standard library only
├── LICENSE
└── README.md
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## What this cannot do

- **There is no live ambulance fleet data source for this.** No
  public registry, API or government system publishes real-time
  ambulance locations, statuses or ETAs, so this tool cannot query
  one. It searches only its own built-in list.
- **All data is fictional DEMO data.** The ten ambulances, their
  unit codes, names, bases, statuses, equipment levels and
  distances were invented for this project so the search, ETA and
  ranking logic can be demonstrated and tested. No real ambulance
  service, hospital, emergency organisation or person is named
  anywhere in this project.
- **It cannot dispatch a real ambulance.** A DISPATCH line here
  means "dispatch in the fictional demo data", nothing more. It
  cannot phone anyone, book a crew, or confirm that a real
  ambulance is coming. In a real emergency, call your real local
  emergency number.
- **ETAs are demo estimates**, not measured travel times — they do
  not account for traffic, road conditions, weather or how long
  the journey actually takes.
- **The first-aid guidance is general information for a
  demonstration**, not medical advice for a specific patient. In a
  real emergency, follow the instructions of the emergency
  operator on the phone.

## Notes and limits

- The ranking score is a simple, explained formula (status base,
  minus distance, plus an advanced-equipment bonus) — it is a way
  to order a short demo list, not a medical triage decision. In a
  real emergency, the nearest available ambulance matters more
  than any score.
- Distances are demo figures measured from the caller's area, not
  live GPS positions or measured routes.
- Everything runs locally. Nothing you enter is sent anywhere.

## License

MIT — see [LICENSE](LICENSE).
