"""Rebuild the fixed 2001–2019 Newfoundland and Labrador regular gasoline archive."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SOURCE = 'https://opendata.gov.nl.ca/public/opendata/filedownload/?file-id=16996'
LANDING = 'https://opendata.gov.nl.ca/public/opendata/page/?id=501&page-id=datasetdetails'
SHEET = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
TARGET = Path(__file__).resolve().parents[1] / 'web/data/nl-gas-history.json'


def parse(body):
    with ZipFile(BytesIO(body)) as workbook:
        strings = [''.join(t.text or '' for t in item.iter(SHEET+'t'))
                   for item in ET.fromstring(workbook.read('xl/sharedStrings.xml'))]
        sheet = ET.fromstring(workbook.read('xl/worksheets/sheet1.xml'))
    rows = []
    for row in sheet.iter(SHEET+'row'):
        fields = {}
        for cell in row.iter(SHEET+'c'):
            value = cell.findtext(SHEET+'v')
            if value is not None:
                column = re.fullmatch(r'([A-Z]+)\d+', cell.attrib['r'])[1]
                fields[column] = strings[int(value)] if cell.get('t') == 's' else value
        if fields:
            rows.append(fields)
    if ('Regular Unleaded Self-Serve' not in rows[0]['A']
            or 'per litre including all applicable taxes' not in rows[1]['A']
            or rows[2]['A'] != 'Zone' or rows[3]['A'].split() != ['Geographic','Area']):
        raise ValueError('Unexpected NL price table')
    columns = [key for key in rows[2] if key != 'A']
    zones = [{'zone': rows[2][c].strip(), 'area': ' '.join(rows[3][c].split())} for c in columns]
    if len({(z['zone'], z['area']) for z in zones}) != len(columns):
        raise ValueError('Duplicate NL zone and geographic area')
    editions = {}
    for row in rows[4:]:
        day = (date(1899,12,30) + timedelta(days=int(row['A']))).isoformat()
        if day in editions:
            raise ValueError('Duplicate NL edition')
        values = []
        for column in columns:
            raw = row.get(column, '').strip()
            price = None if raw in ('', 'N/A') else round(float(raw), 1)
            if price is not None and not 0 < price < 1000:
                raise ValueError('Invalid NL price')
            values.append(price)
        editions[day] = values
    if not editions or len(editions) != len(rows[4:]) or min(editions) != '2001-10-15' or max(editions) != '2019-01-31':
        raise ValueError('Review the archive coverage before publishing a changed edition')
    return {'zones': zones, 'editions': dict(sorted(editions.items())), 'source': SOURCE,
            'landing': LANDING, 'source_sha256': sha256(body).hexdigest()}


if __name__ == '__main__':
    with urlopen(Request(SOURCE, headers={'User-Agent': 'CoolCode Fuel Window'}), timeout=45) as response:
        data = parse(response.read(2_000_000))
    data['checked_at'] = datetime.now(timezone.utc).date().isoformat()
    temporary = TARGET.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'))+'\n')
    temporary.replace(TARGET)
    print(f"{len(data['editions'])} price dates, {len(data['zones'])} published zone series")
