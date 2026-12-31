"""Verify the notice and closed API without touching a real booking."""

import json
import os
import time
import urllib.error
import urllib.request


def get(url, method="GET", body=None):
    request = urllib.request.Request(
        url, data=body, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


for base in (os.environ["SITE_URL"], os.environ["LEGACY_SITE_URL"]):
    for path in ("/", "/admin", "/organizer.html", "/manage.html"):
        for attempt in range(12):
            status, body = get(base + path)
            if status == 200 and 'data-season-closed="2026"' in body:
                break
            if attempt == 11:
                raise RuntimeError("Closed notice not visible at " + base + path)
            time.sleep(5)
        assert "noindex" in body and "app.js" not in body and "organizer.js" not in body
        print("Season closed notice verified: " + base + path)
api = os.environ["API_URL"]
status, body = get(api + "/health")
assert status == 200 and json.loads(body)["seasonClosed"]
status, body = get(api + "/schedule")
assert status == 200 and json.loads(body)["shifts"] == []
for method, path, payload in (
    ("POST", "/bookings", b"{}"),
    ("GET", "/bookings/closed-season-verification", None),
    ("POST", "/bookings/closed-season-verification/cancel", b"{}"),
):
    status, body = get(api + path, method, payload)
    assert status == 410 and json.loads(body)["code"] == "season_closed"
print(
    "API verified: historical rosters hidden; signup and management actions blocked; no records changed."
)
