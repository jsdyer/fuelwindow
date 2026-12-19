"""One statewide FuelCheck edition. Credentials stay in the caller's Actions step."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPRedirectHandler, build_opener
import base64
import json
import os
import re
import sys
import uuid

WEB = Path(__file__).resolve().parents[1] / "web"
KEYS = ("NSW_FUEL_API_KEY", "NSW_FUEL_API_SECRET")
HOST = "https://api.onegov.nsw.gov.au"
TOKEN = HOST + "/oauth/client_credential/accesstoken?grant_type=client_credentials"
PRICES = HOST + "/FuelPriceCheck/v1/fuel/prices"
ORIGIN = "https://api.nsw.gov.au/Product/Index/22"
CREDIT = "NSW Fair Trading, FuelCheck. Filtered and reformatted by CoolCode."
LICENCE = "https://creativecommons.org/licenses/by-sa/4.0/"
UTC = timezone.utc
# Per-litre codes in the NSW FuelCheck price-history catalogue. A future
# product must have its unit checked before it can enter a fill calculation.
LIQUID = frozenset(("U91", "P98", "PDL", "E10", "P95", "DL", "LPG", "E85", "B20"))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Refusing redirects")


class InvalidEdition(ValueError):
    """Only fixed reason labels may leave the collection step."""


def get_json(url, headers, limit):
    req = Request(url, headers={"User-Agent": "CoolCode Fuel Window/1 (+https://coolcode.ca/fuelwindow/)",
                                "Accept": "application/json", **headers})
    with build_opener(NoRedirect()).open(req, timeout=60) as reply:
        if reply.status != 200:
            raise InvalidEdition("unexpected status")
        raw = reply.read(limit + 1)
    if len(raw) > limit:
        raise InvalidEdition("size limit")
    return json.loads(raw, parse_float=Decimal)


def checked_text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError
    return " ".join(value.split())


def station_code(value):
    if not re.fullmatch(r"[0-9]{1,15}", str(value)):
        raise ValueError
    return str(value)


def stamp(dt):
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def update_time(value, now):
    # The API does not include an offset. Preserve the wall time as printed.
    for form in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %I:%M:%S %p",
                 "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
                 "%d/%m/%Y %H:%M", "%d/%m/%Y %I:%M %p"):
        try:
            dt = datetime.strptime(value.strip(), form)
        except ValueError:
            continue
        if dt.year < 2016 or dt > now.replace(tzinfo=None) + timedelta(hours=15):
            raise ValueError
        return dt
    raise ValueError


def normalize(doc, now, previous=None, minimum=(1500, 4000)):
    stations, index = {}, {}
    errors = Counter()
    if not isinstance(doc, dict) or not all(isinstance(doc.get(k), list) for k in ("stations", "prices")):
        raise InvalidEdition("response shape")
    if len(doc["stations"]) < minimum[0] or len(doc["prices"]) < minimum[1]:
        raise InvalidEdition("incomplete response")
    for row in doc["stations"]:
        try:
            code = station_code(row["code"])
            item = {"code": code, "name": checked_text(row["name"], 180),
                    "address": checked_text(row["address"], 300),
                    "brand": checked_text(row.get("brand") or "Independent / unspecified", 100),
                    "prices": []}
        except (ValueError, TypeError, KeyError):
            errors["station"] += 1
            continue
        if code in stations:
            raise InvalidEdition("duplicate station")
        stations[code] = item

    for row in doc["prices"]:
        field = "stationcode"
        try:
            code = station_code(row["stationcode"])
            field = "grade"
            fuel = checked_text(row["fueltype"], 12)
            if fuel not in LIQUID:
                errors["otherProducts"] += 1
                continue
            field = "amount"
            if row["price"] is None:
                errors["unpriced"] += 1
                continue
            cents = Decimal(str(row["price"]))
            if cents in (0, -1):
                errors["unpriced"] += 1
                continue
            if not cents.is_finite() or not 0 < cents <= 1000 or cents != cents.quantize(Decimal("0.1")):
                raise ValueError
            field = "updated"
            updated = update_time(row["lastupdated"], now)
        except (InvalidOperation, TypeError, AttributeError, ValueError, KeyError):
            errors[field] += 1
            continue
        if code not in stations:
            errors["unmatched"] += 1
            continue
        key = (code, fuel)
        if key in index:
            raise InvalidEdition("duplicate station and fuel")
        index[key] = updated
        stations[code]["prices"].append({"fuel": fuel, "cents": float(cents),
                                        "updated": updated.isoformat(sep=" ")})
    accepted = [station for station in stations.values() if station["prices"]]
    errors["withoutPrice"] = len(stations) - len(accepted)
    if errors["station"] * 100 > len(doc["stations"]):
        raise InvalidEdition("station fields")
    # Publish aggregate counts only, including diagnosed rejections.
    print("NSW count audit", len(doc["stations"]), len(doc["prices"]), dict(errors))
    bad = sum(errors[key] for key in ("stationcode", "grade", "amount", "updated", "unmatched"))
    if bad * 100 > len(doc["prices"]) or errors["unpriced"] * 5 > len(doc["prices"]):
        raise InvalidEdition("price fields or join")
    if len(accepted) < minimum[0] or len(index) < minimum[1]:
        raise InvalidEdition("too few valid records")
    if previous:
        if stamp(now) <= previous["checkedAt"]:
            raise InvalidEdition("clock rollback")
        if len(accepted) < previous["stationCount"] * .9 or len(index) < previous["priceCount"] * .85:
            raise InvalidEdition("coverage fell")
    if not any(fuel == "U91" for _, fuel in index) or max(index.values()) < now.replace(tzinfo=None) - timedelta(days=3):
        raise InvalidEdition("missing regular petrol or old edition")
    for station in accepted:
        station["prices"].sort(key=lambda p: p["fuel"])
    return {"checkedAt": stamp(now), "source": ORIGIN, "credit": CREDIT, "licence": LICENCE,
            "sourceStations": len(doc["stations"]), "sourcePrices": len(doc["prices"]),
            "stationCount": len(accepted), "priceCount": len(index), "excluded": dict(errors),
            "stations": sorted(accepted, key=lambda s: s["code"])}


def save(path, obj):
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    tmp.replace(path)


def run(web=WEB, env=os.environ, request=get_json, now=None):
    now = now or datetime.now(UTC)
    output = web / "data/nsw.json"
    health = web / "api-health.json"
    previous = json.loads(output.read_text()) if output.is_file() else None
    good = previous and previous["checkedAt"]
    scheduled = env.get("GITHUB_EVENT_NAME") == "schedule"
    old = json.loads(health.read_text()) if health.is_file() else []
    if scheduled and good and timedelta(0) <= now - datetime.fromisoformat(good) < timedelta(hours=12) and all(
            item.get("status") == "ok" for item in old) and len(old) == 2:
        print("Recent verified edition already captured. Leaving its check times unchanged.")
        return 0
    values = [env.get(key, "").strip() for key in KEYS]
    status, phase = "invalid", "configuration"
    if not all(values):
        status = "missing"
    elif any(not re.fullmatch(r"[!-~]+", value) or ":" in value for value in values):
        status = "rejected"
    elif scheduled and any(entry.get("status") == "rejected" for entry in old):
        # Never repeatedly submit a refused credential. A manual run rechecks after repair.
        print("Previous access was rejected. Check the pair and run the FuelCheck workflow manually.")
        return 1
    else:
        try:
            key, secret = values
            basic = base64.b64encode(f"{key}:{secret}".encode()).decode()
            phase = "authorization"
            grant = request(TOKEN, {"Authorization": "Basic " + basic}, 65536)
            bearer = grant.get("access_token")
            if not isinstance(bearer, str) or not re.fullmatch(r"[!-~]{8,4096}", bearer):
                raise InvalidEdition("authorization response")
            phase = "statewide prices"
            doc = request(PRICES, {"Authorization": "Bearer " + bearer, "apikey": key,
                           "transactionid": str(uuid.uuid4()),
                           "requesttimestamp": datetime.now(UTC).strftime("%d/%m/%Y %I:%M:%S %p"),
                           "Content-Type": "application/json; charset=utf-8"}, 16_000_000)
            phase = "validation"
            edition = normalize(doc, now, previous)
            encoded = json.dumps(edition, ensure_ascii=False)
            if any(value in encoded for value in [key, secret, basic, bearer]):
                raise InvalidEdition("unexpected response")
            save(output, edition)
            good, status = edition["checkedAt"], "ok"
            print(f"Verified {edition['stationCount']} stations and {edition['priceCount']} prices")
        except HTTPError as error:
            status = ("rejected" if error.code in (401, 403) else "quota" if error.code == 429
                      else "upstream" if error.code >= 500 else "invalid")
            print("HTTP status", int(error.code))
        except (URLError, OSError, HTTPException):
            status = "upstream"
        except InvalidEdition as error:
            print("Edition check failed:", error)
        except Exception:
            # Do not publish tracebacks, response bodies, tokens or request headers.
            status = "invalid"
    rows = [{"key": name, "status": "pending" if status == "missing" and value else status,
             "checkedAt": stamp(now), "lastSuccessAt": good} for name, value in zip(KEYS, values)]
    save(health, rows)
    if status != "ok":
        print("FuelCheck check failed during", phase, "·", status)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run())
