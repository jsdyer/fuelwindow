"""Build the self-contained Canadian detour comparison from verified snapshots."""
import json
from html import escape

from search_metadata import add_search_metadata


def build_data(stage):
    def read(name):
        return json.loads((stage / name).read_text(encoding='utf-8'))

    config = read('config.json')
    city = read('data/city-prices.json')
    sources = read('data/prices.json')['sources']
    provenance = ('checked_at', 'last_attempt_at', 'status', 'label', 'url')
    month = city['edition']
    averages = [
        dict(id=row['id'], city=row['city'], price=row['prices'][month])
        for row in city['cities'] if row['prices'].get(month) is not None
    ]
    groups = [{
        **{key: city[key] for key in provenance if key in city},
        'url': city['source'], 'label': 'Statistics Canada', 'month': month,
        'prices': averages,
    }]
    for source in sources:
        limits = [row for row in source['prices'] if row['fuel'] != 'furnace']
        if limits:
            groups.append({**{key: source[key] for key in provenance if key in source},
                           'prices': limits})
    return {
        'defaults': {**config['detour'], 'litres': config['litres'],
                     'consumption': config['consumption']},
        'staleHours': config['stale_hours'], 'groups': groups,
    }


def write_detour_page(stage, tool, reporting):
    path = stage / 'gas-detour/index.html'
    details = {**tool, 'url': tool['url'] + 'gas-detour/',
               'title': 'Is Cheaper Gas Worth the Drive and Wait? Canadian Gas Calculator',
               'description': 'Compare two Canadian pump prices in cents per litre. See net fuel savings, the break-even distance and how many minutes you can afford to wait.'}
    data = json.dumps(build_data(stage), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    fields = {'{{TITLE}}': escape(details['title']), '{{DESCRIPTION}}': escape(details['description']),
              '{{DETOUR_DATA}}': data, **reporting}
    page = path.read_text(encoding='utf-8')
    for placeholder, value in fields.items():
        page = page.replace(placeholder, value)
    path.write_text(add_search_metadata(page, details, category='FinanceApplication'), encoding='utf-8')
