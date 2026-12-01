import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from refresh import ROOT, nb_schedule

# Minimal constructed layout, omitting the Board's intervening cost columns.
NB_TEXT = '''Price Schedule - New Brunswick Maximum Allowable Prices and Delivery Cost
These prices are in effect commencing 12:01 a.m., Friday November 27, 2026
All prices are in cents per litre. Maximum Total Price (incl. HST)
Regular Gasoline
    151.0 to maximum of     156.5
  Self-Serve
Regular Gasoline
    154.45 to maximum of     159.9
  Full-Serve
Ultra-Low Sulphur
Diesel Fuel    227.36  to maximum of     232.8
  Self-Serve
Ultra-Low Sulphur
Diesel Fuel    230.81  to maximum of     236.3
  Full-Serve
Grand Manan
'''


class AtlanticTests(unittest.TestCase):
    def test_nb_cap_and_date(self):
        rows = nb_schedule(NB_TEXT)
        self.assertEqual([(r['fuel'],r['min'],r['max']) for r in rows],
                         [('regular',None,156.5),('diesel',None,232.8)])
        self.assertTrue(all(r['effective_date']=='2026-11-27' for r in rows))

    def test_nb_layout_changes_are_rejected(self):
        for old,new in [('Friday November 27, 2026','tomorrow'),
                        ('Self-Serve','Full-Serve'),('to maximum of','base price')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                nb_schedule(NB_TEXT.replace(old,new))

    def test_archive_preserves_same_number_different_areas_and_absent_prices(self):
        data = json.loads((ROOT/'web/data/nl-gas-history.json').read_text())
        zone11 = [z['area'] for z in data['zones'] if z['zone']=='11']
        self.assertEqual(len(set(zone11)),2)
        self.assertEqual(data['editions']['2001-10-15'][:2], [75.3,None])
        self.assertEqual(data['editions']['2019-01-31'][:2], [111.2,111.7])
        self.assertTrue(all(len(row)==len(data['zones']) for row in data['editions'].values()))
