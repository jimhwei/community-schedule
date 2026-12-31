"""Cold-session PerfectMind client (read-only: only booking page GET + ClassesV2 POST)."""
import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from html import unescape

import requests

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

CITIES = {
    "vaughan": {
        "base": "https://vaughan.perfectmind.com/25076",
        "origin": "https://vaughan.perfectmind.com",
        "calendarId": "71fe848e-2dbd-4ec5-92fa-7f2d0ad09354",
        "widgetId": "dff88c8a-0b78-4a94-9dde-250040385300",
        "time_range": False,
        "locations": {
            "Carrville Community Centre": "9f5a7f76-4ce1-439f-bfd3-4816b8550c64",
            "Maple Community Centre": "7878bfce-2210-4ad6-be67-174d0ed2aa2b",
        },
    },
    "markham": {
        "base": "https://cityofmarkham.perfectmind.com",
        "origin": "https://cityofmarkham.perfectmind.com",
        "calendarId": "39bd5c76-e07f-43f3-af24-c6969091dbb4",
        "widgetId": "6825ea71-e5b7-4c2a-948f-9195507ad90a",
        "time_range": True,
        "locations": {"Pan Am Centre": "f89e4790-9340-4601-99b6-2d5571ab92da"},
        # server-side activity-type filter (ValueKind=2)
        "activities": {"Drop-In Endurance Lane Swim": "85827232-726a-4a42-ab75-481f28bad9f6"},
        "activities_recreational": {
            "Drop-In Recreational Swim": "98330ed3-a054-414a-99cd-214271cda42b"},
    },
}
DAYS_WIDE = 14
DELAY = 1.0


def page_url(c):
    return (f"{c['base']}/Clients/BookMe4BookingPages/Classes?calendarId={c['calendarId']}"
            f"&widgetId={c['widgetId']}&embed=False")


def parse_token(html):
    for m in re.finditer(r"<input[^>]*>", html):
        tag = m.group(0)
        if "__RequestVerificationToken" in tag:
            v = re.search(r'value="([^"]*)"', tag)
            if v:
                return unescape(v.group(1))
    return None


def new_session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "en-CA,en;q=0.9"})
    return s


def fetch_page(s, c):
    r = s.get(page_url(c), headers={"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
              timeout=30)
    return r, parse_token(r.text)


def build_form(c, token, start, end, page=0, extra=None, location=None, activity=None):
    f = {"calendarId": c["calendarId"], "widgetId": c["widgetId"], "page": str(page)}
    vals = [("Keyword", "", "", 9)]
    if location:  # (name, guid): one request per location
        vals.append((location[0], location[1], "", 5))
    if activity:  # (name, guid)
        vals.append((activity[0], activity[1], "", 2))
    vals += [("Date Range", f"{start}T00:00:00.000Z", f"{end}T00:00:00.000Z", 6)]
    if c["time_range"]:
        vals.append(("Time Range", "", "", 7))
    vals.append(("Age", "0", "1188", 0))
    for i, (n, v, v2, k) in enumerate(vals):
        f[f"values[{i}][Name]"] = n
        f[f"values[{i}][Value]"] = v
        f[f"values[{i}][Value2]"] = v2
        f[f"values[{i}][ValueKind]"] = str(k)
    if token is not None:
        f["__RequestVerificationToken"] = token
    if extra:
        f.update(extra)
    return f


def post_classes(s, c, form, headers_extra=None):
    h = {"Accept": "application/json, text/javascript, */*; q=0.01",
         "X-Requested-With": "XMLHttpRequest",
         "Origin": c["origin"], "Referer": page_url(c)}
    if headers_extra:
        h.update(headers_extra)
    return s.post(f"{c['base']}/Clients/BookMe4BookingPagesV2/ClassesV2", data=form,
                  headers=h, timeout=60, allow_redirects=False)


def default_range(days=DAYS_WIDE):
    t = datetime.now(ZoneInfo("America/Toronto")).date()  # runners are UTC
    return t.isoformat(), (t + timedelta(days=days)).isoformat()


def sleep():
    time.sleep(DELAY)
