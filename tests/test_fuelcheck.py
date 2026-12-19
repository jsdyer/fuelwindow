from contextlib import redirect_stdout
from datetime import datetime, timezone, timedelta
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import fuelcheck as f

NOW = datetime(2026, 12, 19, 19, 35, tzinfo=timezone.utc)
DUMMY = dict(zip(f.KEYS, ("fake-consumer", "example-credential")))


def snapshot(size=2):
    return {
        "stations": [dict(code=str(i), name="Example " + str(i), address="Main Rd, NSW 2150", brand="Demo",
                          omitted="private") for i in range(size)],
        "prices": [dict(stationcode=i, fueltype=fuel, price="189.9", lastupdated="19/12/2026 06:17:02")
                   for i in range(size) for fuel in ("U91", "DL", "P98")],
    }


class ValidationTests(unittest.TestCase):
    def normalize(self, data):
        return f.normalize(data, NOW, minimum=(1, 1))

    def test_station_join_and_dates(self):
        data = snapshot(4)
        data["stations"].reverse()
        data["prices"][0]["lastupdated"] += " PM"
        row = self.normalize(data)
        self.assertEqual(row["stationCount"], 4)
        self.assertEqual(row["priceCount"], 12)
        self.assertEqual(row["stations"][0]["prices"][-1], dict(
            fuel="U91", cents=189.9, updated="2026-12-19 18:17:02"))
        self.assertNotIn("omitted", json.dumps(row))
        self.assertEqual({s["code"] for s in row["stations"]}, {"0", "1", "2", "3"})

    def test_skip_unavailable_or_unverified_products(self):
        doc = snapshot(10)
        doc['prices'][0].update(price=None)
        doc['prices'][1].update(fueltype="UNKNOWN")
        doc['prices'][2].update(price=0)
        out = self.normalize(doc)
        self.assertEqual(out["excluded"]["otherProducts"], 1)
        self.assertEqual(out["excluded"]["unpriced"], 2)
        self.assertEqual(out["priceCount"], 27)
        self.assertEqual(out["stationCount"], 9)

    def test_bad_edition(self):
        for edit in [lambda d: d["stations"].append(d["stations"][0]),
                     lambda d: d["prices"].append(d["prices"][0]),
                     lambda d: d["prices"][0].update(stationcode="999"),
                     lambda d: d["prices"][0].update(price="NaN"),
                     lambda d: d["prices"][0].update(price=-50),
                     lambda d: d["prices"][0].update(lastupdated="01/02/2099 09:10:22"),
                     lambda d: d["stations"][0].update(code="??")]:
            d = snapshot()
            edit(d)
            with self.assertRaises(f.InvalidEdition):
                self.normalize(d)
        with self.assertRaises(f.InvalidEdition):
            f.normalize(snapshot(), NOW)
        with self.assertRaises(f.InvalidEdition):
            f.normalize(snapshot(), NOW + timedelta(days=7), minimum=(1,1))

    def test_sparse_errors_counted_and_rollback_rejected(self):
        doc = snapshot(100)
        doc["prices"][0].update(stationcode=213)
        doc["prices"][1].update(price=-1)
        out = self.normalize(doc)
        self.assertEqual(out["priceCount"], 298)
        self.assertEqual(out["excluded"]["unmatched"], 1)
        self.assertEqual(out["excluded"]["unpriced"], 1)
        with self.assertRaises(f.InvalidEdition):
            f.normalize(snapshot(50), NOW + timedelta(minutes=1), out, (1, 1))
        with self.assertRaises(f.InvalidEdition):
            f.normalize(doc, NOW, out, (1, 1))


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.web = Path(temp.name)
        (self.web / "data").mkdir()
        self.path = self.web / "data" / "nsw.json"

    def receipt(self):
        return json.loads((self.web / "api-health.json").read_text())

    def test_pair_and_bounded_calls(self):
        requests = []
        def fetch(url, headers, limit):
            requests.append((url,headers))
            return {"access_token": "test-only-token"} if url == f.TOKEN else snapshot(1501)
        self.assertEqual(f.run(self.web, DUMMY, fetch, NOW), 0)
        self.assertEqual([r[0] for r in requests], [f.TOKEN, f.PRICES])
        self.assertTrue(requests[0][1]["Authorization"].startswith("Basic "))
        self.assertEqual(requests[1][1]["Authorization"], "Bearer test-only-token")
        self.assertEqual(requests[1][1]["apikey"], DUMMY[f.KEYS[0]])
        for row in self.receipt():
            self.assertEqual(row["status"], "ok")
            self.assertEqual(row["checkedAt"], row["lastSuccessAt"])
        self.assertEqual({r["key"] for r in self.receipt()}, set(f.KEYS))
        published = self.path.read_text() + json.dumps(self.receipt())
        for val in [*DUMMY.values(), "test-only-token"]:
            self.assertNotIn(val,published)
        prior = self.receipt()
        self.assertEqual(f.run(self.web, {**DUMMY, "GITHUB_EVENT_NAME":"schedule"}, fetch, NOW+timedelta(hours=1)),0)
        self.assertEqual(len(requests),2)
        self.assertEqual(self.receipt(), prior)

    def test_no_credential_behavior(self):
        calls = []
        for key in f.KEYS:
            env = {key: DUMMY[key]}
            self.assertEqual(f.run(self.web, env, lambda *args: calls.append(args), NOW), 1)
            self.assertEqual([r["status"] for r in self.receipt()],
                             ["pending" if k == key else "missing" for k in f.KEYS])
        self.assertFalse(calls)
        self.assertFalse(self.path.exists())

    def test_retain_previous_even_if_upstream_sends_garbage(self):
        safe = json.dumps(dict(checkedAt="2026-12-18T15:45:00Z"))
        self.path.write_text(safe)
        for status, failure in [("upstream", HTTPError("url", 503, "", {}, None)),
                                ("quota", HTTPError("url", 429, "", {}, None)),
                                ("invalid", ValueError("sensitive detail")),
                                ("rejected", HTTPError("url", 401, "", {}, None))]:
            with redirect_stdout(StringIO()) as captured:
                def fail(*a):
                    raise failure
                self.assertEqual(f.run(self.web, DUMMY, fail, NOW), 1)
            self.assertNotIn("sensitive detail", captured.getvalue() + str(self.receipt()))
            self.assertEqual(self.path.read_text(), safe)
            for row in self.receipt():
                self.assertEqual(row["status"], status)
                self.assertEqual(row["lastSuccessAt"], "2026-12-18T15:45:00Z")
        calls = []
        f.run(self.web, {**DUMMY, "GITHUB_EVENT_NAME":"schedule"}, lambda *args: calls.append(1), NOW)
        self.assertFalse(calls)

    def test_deny_redirects_and_echoed_credentials(self):
        with self.assertRaises(ValueError):
            f.NoRedirect().redirect_request(None,None,302,None,None,None)
        def echo(url,*args):
            doc = snapshot(1500)
            doc["stations"][2]["name"]="test-only-token"
            return {"access_token":"test-only-token"} if url == f.TOKEN else doc
        self.assertEqual(f.run(self.web,DUMMY,echo,NOW),1)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.receipt()[0]["status"],"invalid")
