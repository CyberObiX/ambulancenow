"""Web UI for AmbulanceNow (standard library only).

Run:
    python app.py            # serves on http://127.0.0.1:8014
    python app.py --port 8080

Everything runs locally; nothing you enter is sent anywhere. All
ambulance data is fictional DEMO data — this tool does not query any
real ambulance service, and a result here cannot dispatch a real
ambulance. In a real emergency, call your real local emergency
number.
"""

from __future__ import annotations

import argparse
import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from checker import (
    DEMO_AREAS,
    DEMO_AVG_SPEED_KMH,
    EQUIPMENT_LABELS,
    EQUIPMENT_LEVELS,
    search_ambulances,
)

FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>AmbulanceNow — nearest ambulance (DEMO)</title>
<style>
body {{ font-family: sans-serif; max-width: 720px; margin: 2em auto; padding: 0 1em; }}
label {{ display: block; margin-top: 1em; font-weight: bold; }}
input[type=text], select {{ width: 100%; padding: 0.5em; margin-top: 0.25em; }}
button {{ margin-top: 1em; padding: 0.6em 1.2em; font-size: 1em; }}
li {{ margin-bottom: 0.5em; }}
.demo {{ background: #fff3cd; border: 1px solid #e6c200; padding: 0.75em; }}
.dispatch {{ background: #e6f4ea; border: 1px solid #1a7f37; padding: 0.75em; }}
.verdict {{ font-weight: bold; }}
.available {{ color: #1a7f37; }}
.oncall {{ color: #9a6700; }}
.offduty {{ color: #b3261e; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 1em; }}
th, td {{ border: 1px solid #ccc; padding: 0.4em 0.6em; text-align: left; }}
</style></head>
<body>
<h1>AmbulanceNow</h1>
<p>Find the nearest available ambulance to a caller's area, with a
live-style ETA and a dispatch summary — including what to do while
waiting. Pick the caller's area, the equipment level needed and how
far the ambulance may travel. Everything runs on this computer —
nothing you enter leaves it.</p>
<p class="demo"><b>DEMO DATA WARNING:</b> every ambulance listed here
is fictional and every distance, status and ETA is made up, for
demonstration only. There is no live fleet data source behind this
tool. It <b>cannot</b> dispatch a real ambulance — in a real
emergency, call your real local emergency number.</p>
<form method="post" action="/">
  <label>Caller area
    <select name="area">
      {area_options}
    </select></label>
  <label>Equipment level needed
    <select name="equipment">
      {equipment_options}
    </select></label>
  <label>Maximum distance in km
    <input type="text" name="distance" value="{distance}"></label>
  <label><input type="checkbox" name="available_only" value="yes" {available_checked}>
    Available ambulances only</label>
  <button type="submit">Find the nearest ambulance</button>
</form>
{result}
</body></html>
"""

RESULT_HTML = """<hr>
<h2>Results — {area}, {equipment} within {distance:g} km{avail}</h2>
<p class="dispatch"><b>DISPATCH:</b> {headline}</p>
<p>{summary}</p>
<table>
<tr><th>Unit (DEMO)</th><th>Base</th><th>Area</th><th>Distance</th>
<th>ETA</th><th>Status</th><th>Equipment</th><th>Verdict</th></tr>
{rows}
</table>
<h2>What to do while waiting</h2>
<p>General first-aid guidance (DEMO — general information, not
medical advice for a specific patient):</p>
<ul>{first_aid}</ul>
<h2>What to remember</h2>
<ul>{advice}</ul>
"""

ROW_HTML = """<tr><td>{unit}<br>{name}</td><td>{base}</td><td>{area}</td>
<td>{distance:g} km</td><td>about {eta} min</td><td>{status}</td>
<td>{equipment}</td><td class="verdict {css}">{verdict}</td></tr>
"""

VERDICT_CSS = {
    "AVAILABLE": "available",
    "ON CALL": "oncall",
    "OFF DUTY": "offduty",
}


def _render_result(result) -> str:
    area = result.area or "Any area"
    equipment = (EQUIPMENT_LABELS[result.equipment]
                 if result.equipment else "Any equipment level")
    avail = ", available only" if result.available_only else ""
    if not result.results:
        summary = ("No DEMO ambulance matches that search. Try a "
                   "larger maximum distance, another area, or any "
                   "equipment level.")
    else:
        summary = (
            f"{len(result.available)} of {len(result.results)} "
            f"ambulance(s) in range are available; "
            f"{result.unavailable_in_range} in range are busy or "
            f"off duty; {result.excluded_out_of_range} DEMO "
            f"ambulance(s) are beyond the distance limit."
        )
    rows = "".join(
        ROW_HTML.format(
            unit=html.escape(item.ambulance.unit),
            name=html.escape(item.ambulance.name),
            base=html.escape(item.ambulance.base),
            area=html.escape(item.ambulance.area),
            distance=item.ambulance.distance_km,
            eta=item.eta_minutes,
            status=html.escape(item.ambulance.status),
            equipment=html.escape(
                EQUIPMENT_LABELS[item.ambulance.equipment]),
            verdict=html.escape(item.verdict),
            css=VERDICT_CSS[item.verdict],
        )
        for item in result.results
    )
    first_aid = "".join(
        f"<li>{html.escape(a)}</li>"
        for a in result.dispatch.first_aid
    ) if result.dispatch else ""
    advice = "".join(
        f"<li>{html.escape(a)}</li>" for a in result.advice
    )
    headline = (html.escape(result.dispatch.headline)
                if result.dispatch else "")
    return RESULT_HTML.format(
        area=html.escape(area),
        equipment=html.escape(equipment),
        distance=result.max_distance_km,
        avail=html.escape(avail),
        headline=headline,
        summary=html.escape(summary),
        rows=rows,
        first_aid=first_aid,
        advice=advice,
    )


def _area_options(selected: str | None) -> str:
    rows = ['<option value=""{}>Any area</option>'.format(
        " selected" if selected is None else "")]
    for area in DEMO_AREAS:
        sel = " selected" if area == selected else ""
        rows.append(
            f'<option value="{html.escape(area)}"{sel}>'
            f"{html.escape(area)}</option>"
        )
    return "\n".join(rows)


def _equipment_options(selected: str | None) -> str:
    rows = ['<option value=""{}>Any level</option>'.format(
        " selected" if selected is None else "")]
    for key in EQUIPMENT_LEVELS:
        sel = " selected" if key == selected else ""
        rows.append(
            f'<option value="{key}"{sel}>'
            f"{html.escape(EQUIPMENT_LABELS[key])}</option>"
        )
    return "\n".join(rows)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _page(self, area=None, equipment=None, distance="20",
              available_only=False, result="") -> str:
        return FORM_HTML.format(
            area_options=_area_options(area),
            equipment_options=_equipment_options(equipment),
            distance=html.escape(distance),
            available_checked="checked" if available_only else "",
            result=result,
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        self._send(self._page())

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        fields = urllib.parse.parse_qs(
            self.rfile.read(length).decode("utf-8", "replace"))

        def get(name: str) -> str:
            return fields.get(name, [""])[0].strip()

        area = get("area") or None
        equipment = get("equipment") or None
        distance_text = get("distance") or "50"
        available_only = "available_only" in fields
        try:
            distance = float(distance_text)
            result = search_ambulances(area, equipment, distance,
                                       available_only=available_only)
            rendered = _render_result(result)
        except ValueError as exc:
            rendered = (
                "<hr><p><b>Error:</b> "
                f"{html.escape(str(exc))}</p>"
                "<p>Check the area, equipment level and distance "
                "and try again.</p>"
            )
        self._send(self._page(
            area=area,
            equipment=equipment,
            distance=distance_text,
            available_only=available_only,
            result=rendered,
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description="AmbulanceNow web UI")
    parser.add_argument("--port", type=int, default=8014)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port} — press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()
