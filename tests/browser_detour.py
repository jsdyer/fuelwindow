"""Canadian detour checks used by browser_smoke.py."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check_detour(browser, base):
    errors = []
    for width in (320, 390, 1280):
        page = browser.new_page(viewport={'width':width, 'height':915})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base)
        page.locator('a.detour-link').click()
        page.locator('#calculator').wait_for()
        assert page.locator('link[rel="canonical"]').get_attribute('href') == 'https://coolcode.ca/fuelwindow/gas-detour/'
        assert page.locator('#verdict').inner_text() == 'Save $1.30'
        assert '$6.50/h' in page.locator('#explanation').inner_text()
        assert page.locator('a[lang="fr"]').get_attribute('href') == 'https://regieessencequebec.ca/'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('.quick-result').is_visible() == (width < 800)
        page.locator('#include-time').click()
        assert page.locator('#verdict').inner_text() == 'Spend $2.70 more'
        assert '3.9 extra minutes' in page.locator('#minute-limit').inner_text()
        assert '144.6¢/L' in page.locator('#price-limit').inner_text()
        page.locator('#litres').fill('')
        assert page.locator('#validation').is_visible() and page.locator('#copy').is_disabled()
        page.locator('#litres').fill('60.5')
        page.locator('#km').fill('0')
        page.locator('#skip-time').click()
        assert page.locator('#verdict').inner_text() == 'Save $3.03'
        page.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined})")
        page.locator('#copy').click()
        url = page.locator('#manual-copy').input_value()
        assert url == base + 'gas-detour/#v1=155,150,60.5,8,0,12,0'
        page.goto(base)
        page.goto(url)
        page.locator('#calculator').wait_for()
        assert page.locator('#litres').input_value() == '60.5'
        assert page.locator('#verdict').inner_text() == 'Save $3.03'
        page.locator('#reset-example').click()
        assert page.url == base + 'gas-detour/'
        assert page.locator('#verdict').inner_text() == 'Save $1.30'
        groups = json.loads(page.locator('#detour-data').text_content())['groups']
        assert page.locator('#benchmark option').count() == sum(len(g['prices']) for g in groups)
        page.locator('#benchmark').select_option(groups[0]['prices'][0]['id'])
        assert groups[0]['month'] in page.locator('#reference-note').inner_text()
        page.locator('#apply').click()
        assert float(page.locator('#near').input_value()) == groups[0]['prices'][0]['price']
        for group in groups:
            if group['status'] == 'retained':
                page.locator('#benchmark').select_option(group['prices'][0]['id'])
                assert 'failed' in page.locator('#warning').inner_text()
        page.goto(base)
        page.locator('#prices tr').first.wait_for()
        page.locator('#price').select_option('pei-island-furnace-delivery')
        assert page.locator('#detour-note').is_hidden()
        row = groups[1]['prices'][0]
        page.locator('#price').select_option(row['id'])
        page.locator('#detour-price').click()
        page.locator('#calculator').wait_for()
        assert float(page.locator('#near').input_value()) == row['max']
        assert row['effective_date'] in page.locator('#origin').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=ROOT/'browser-checks'/f'detour-{width}.png', full_page=True)
        page.close()
    assert not errors, errors
