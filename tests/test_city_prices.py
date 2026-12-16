import csv
import io
from zipfile import ZipFile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from city_prices import FUEL, city_months, refresh


def row(city='Halifax, Nova Scotia', value='188.9', vector='v1', month='2026-10', **extra):
    return {"Type of fuel": FUEL, "GEO": city, "REF_DATE": month, "VECTOR": vector,
            "SCALAR_FACTOR": "units", "UOM": "Cents per litre", "VALUE": value, "STATUS": "", **extra}


class CityPriceTests(unittest.TestCase):
    def test_compares_only_published_cities_same_grade_and_period(self):
        source = [row(month='2026-09'), row(), row(city='Canada', vector='v9'),
                  row(city='Victoria, British Columbia', vector='v2', value='', STATUS='x'),
                  row(**{'Type of fuel': 'Diesel fuel at self service filling stations'})]
        result = city_months(source, minimum_cities=1)
        self.assertEqual(result['city_count'], 1)
        self.assertEqual(result['months'], ['2026-09', '2026-10'])
        self.assertEqual(result['cities'][1]['prices'], {})
        self.assertEqual(result['cities'][0]['prices']['2026-10'], 188.9)

    def test_rejects_duplicates_wrong_units_and_partial_new_month(self):
        for source in [[row(), row()], [row(UOM='Dollars per litre')],
                       [row(), row(month='2026-09', vector='v2')]]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                city_months(source, minimum_cities=1)

    def test_rejects_identity_changes_missing_month_and_dropped_observation(self):
        for source in [
            [row(month='2026-09'), row(city='Victoria, British Columbia')],
            [row(), row(vector='v2')],
            [row(month='2026-08'), row()],
            [row(month='2026-08'), row(month='2026-09', city='Ottawa', vector='v2'),
             row(city='Ottawa', vector='v2'), row()],
        ]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                city_months(source, minimum_cities=1)

    def test_relabelled_series_across_downloads_keeps_previous_snapshot(self):
        rows = [row(city=f'Place {i}', vector=f'v{i}') for i in range(13)]
        old = {**city_months(rows), 'checked_at': '2026-11-20'}
        for incoming in [rows[1:], [{**rows[0], 'GEO': 'New name'}, *rows[1:]]]:
            csv_file = io.StringIO()
            writer = csv.DictWriter(csv_file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(incoming)
            archive = io.BytesIO()
            with ZipFile(archive, 'w') as out:
                out.writestr('18100001.csv', csv_file.getvalue())
            result = refresh(old, fetch=archive.getvalue, now='2026-11-28')
            self.assertEqual(result['status'], 'retained')
            self.assertEqual(result['checked_at'], old['checked_at'])
            self.assertEqual(result['cities'], old['cities'])

    def test_corrupt_source_preserves_known_observation_month_and_check_date(self):
        old = {'edition':'2026-10', 'city_count': 18, 'cities': [], 'checked_at':'2026-11-20'}
        updated = refresh(old, fetch=lambda: b'bad zip', now='2026-11-28')
        self.assertEqual(updated, {**old, 'status':'retained', 'last_attempt_at':'2026-11-28', 'last_error':'BadZipFile'})
        self.assertNotIn('status', old)
