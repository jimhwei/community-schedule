"""Drop-in swim sessions for the 3 locations of interest, next 14 days.
Usage: python swim.py [--recreational] [--parent-tot] [--all-swim] [--days N]
"""
import argparse
import json
import re
import sys

import requests
from datetime import datetime, timezone
from pm_client import *

MAX_PAGES = 10
DROPIN = re.compile(r"drop[- ]?in|length swim|lane swim|lap swim", re.I)
REC = re.compile(r"recreational swim|public swim|leisure swim|family swim|rec swim", re.I)
TOT = re.compile(r"parent\s*(&|and)\s*tot", re.I)
NOT_SWIM = re.compile(r"aquafit|aqua fit|lesson|swim (kids|team)|lifeguard", re.I)


def norm(name):
    return re.sub(r"\s+", " ", name or "").strip()


def kind(name):
    n = norm(name)
    if NOT_SWIM.search(n):
        return None
    if TOT.search(n):
        return "parent-tot"
    if REC.search(n) and not DROPIN.search(n):
        return "recreational"
    if DROPIN.search(n):
        return "drop-in"
    return None


def fetch_location(s, c, token, loc, start, end, activity=None):
    rows, cur = {}, start
    for _ in range(MAX_PAGES):
        sleep()
        r = post_classes(s, c, build_form(c, token, cur, end, location=loc, activity=activity))
        j = r.json()
        for x in j.get("classes", []):
            rows[(x["EventId"], x["OccurrenceDate"], x["FormattedStartTime"])] = x
        nk = j.get("nextKey")
        if not j.get("classes") or not nk or nk <= cur or nk >= end:
            break
        cur = nk
    return list(rows.values())


def collect(want, recreational=False, days=14, all_swim=False):
    """Fetch sessions; returns the data.json structure."""
    start, end = default_range(days)
    out = {"generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "timezone": "America/Toronto", "window": {"start": start, "end": end},
           "includes": sorted(want), "locations": []}
    for city, c in CITIES.items():
        s = new_session()
        r, token = fetch_page(s, c)
        if not token:
            raise RuntimeError(f"{city}: no token (HTTP {r.status_code})")
        for name, guid in c["locations"].items():
            amap = dict(c.get("activities", {}))
            if recreational:
                amap.update(c.get("activities_recreational", {}))
            evs = {}
            for act in list(amap.items()) or [None]:  # server-side activity filter where configured
                for x in fetch_location(s, c, token, (name, guid), start, end, act):
                    evs[(x["EventId"], x["OccurrenceDate"], x["FormattedStartTime"])] = x
            keep = [x for x in evs.values() if x["OccurrenceDate"] <= end.replace("-", "")
                    and (all_swim or kind(x["EventName"]) in want)]
            keep.sort(key=lambda x: (x["OccurrenceDate"],
                                     datetime.strptime(x["FormattedStartTime"], "%I:%M %p")))
            out["locations"].append({"city": city, "name": name, "sessions": [{
                "date": datetime.strptime(x["OccurrenceDate"], "%Y%m%d").strftime("%Y-%m-%d"),
                "start": datetime.strptime(x["FormattedStartTime"], "%I:%M %p").strftime("%H:%M"),
                "end": datetime.strptime(x["FormattedEndTime"], "%I:%M %p").strftime("%H:%M"),
                "name": norm(x["EventName"]), "kind": kind(x["EventName"]),
                "facility": norm(x["Facility"]), "spots": norm(x.get("Spots")) or None,
            } for x in keep]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recreational", action="store_true", help="include recreational swim")
    ap.add_argument("--parent-tot", action="store_true", help="include parent & tot")
    ap.add_argument("--all-swim", action="store_true", help="show everything (debug)")
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--json", metavar="PATH", help="write data.json to PATH instead of printing")
    a = ap.parse_args()
    want = {"drop-in"} | ({"recreational"} if a.recreational else set()) | (
        {"parent-tot"} if a.parent_tot else set())
    data = collect(want, a.recreational, a.days, a.all_swim)
    if a.json:
        with open(a.json, "w") as f:
            json.dump(data, f, indent=1)
        print(f"wrote {a.json}: " + ", ".join(
            f"{l['name']}={len(l['sessions'])}" for l in data["locations"]))
        return
    print(f"Window {data['window']['start']} .. {data['window']['end']}; including: {', '.join(sorted(want))}")
    for loc in data["locations"]:
        print(f"\n## {loc['name']} ({loc['city']}) - {len(loc['sessions'])} sessions")
        day = None
        for x in loc["sessions"]:
            if x["date"] != day:
                day = x["date"]
                print(f"  {datetime.strptime(day, '%Y-%m-%d'):%a %Y-%m-%d}")
            print(f"    {x['start']}-{x['end']}  {x['name']}  @ {loc['name']} / {x['facility']}"
                  f"  {x['spots'] or ''}".rstrip())


if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError as e:
        sys.exit(f"\nNetwork error: could not reach PerfectMind ({type(e).__name__}). "
                 "Check your internet/DNS connection and try again.")
    except requests.exceptions.Timeout:
        sys.exit("\nTimed out talking to PerfectMind. Try again in a minute.")
    except requests.exceptions.RequestException as e:
        sys.exit(f"\nRequest failed: {e}")
