"""Build an offline city calculator and crawlable latest-month table."""
from html import escape
import json

from search_metadata import add_search_metadata


def write_city_page(stage, tool, reporting):
    path = stage / 'city-trip-cost.html'
    data = json.loads((stage / 'data/city-prices.json').read_text(encoding='utf-8'))
    month = data['edition']
    rows = []
    for city in data['cities']:
        value = city['prices'].get(month)
        if value is not None:
            rows.append(f'<tr><th scope="row">{escape(city["city"])}</th><td>{value:.1f}</td></tr>')
    edition = f"Statistics Canada price month {month}. Source checked {data['checked_at'][:10]}."
    if data['status'] == 'retained':
        edition += f" The check on {data['last_attempt_at'][:10]} failed. Showing the last validated prices."
    fields = {'{{MONTH}}': escape(month), '{{CITY_ROWS}}': '\n'.join(rows),
              '{{EDITION}}': escape(edition), '{{SOURCE_TABLE}}': escape(data['source'], quote=True),
              '{{CITY_DATA}}': json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'),
              **reporting}
    page = path.read_text(encoding='utf-8')
    for placeholder, value in fields.items():
        page = page.replace(placeholder, value)
    details = {**tool, 'url': tool['url'] + path.name, 'title': 'Trip Fuel Cost Using Canadian City Gas Prices',
               'description': 'Estimate gasoline costs from driving distance, fuel economy and monthly Canadian city averages.'}
    path.write_text(add_search_metadata(page, details, category='FinanceApplication'), encoding='utf-8')
