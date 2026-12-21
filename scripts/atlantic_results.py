"""Render crawlable price summaries and a historical price comparison."""
from html import escape
import json
from xml.etree import ElementTree as ET

NB_SLUG = 'new-brunswick-gas-diesel-prices'
NL_SLUG = 'newfoundland-labrador-gas-price-history'


def result(directory, tool, slug, title, summary, content):
    page = directory / slug if slug else directory
    page.mkdir(parents=True, exist_ok=True)
    route = f"{tool['url']}results/" + (slug+'/' if slug else '')
    up = '../../' if slug else '../'
    canonical = escape('https://coolcode.ca'+route, quote=True)
    (page/'index.html').write_text(f'''<!doctype html>
<html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · CoolCode</title><meta name="description" content="{escape(summary,quote=True)}">
<link rel="canonical" href="{canonical}"><meta name="theme-color" content="#10263f"><link rel="icon" href="{up}pump.svg"><link rel="stylesheet" href="{up}style.css"></head>
<body><a class="skip" href="#main">Skip to prices</a><header><a class="brand" href="{up}">Fuel Window</a><a href="/">CoolCode.ca</a></header>
<main id="main"><h1>{escape(title)}</h1><p class="intro">{escape(summary)}</p>{content}</main>
<footer><a href="{up}results/">Atlantic fuel price records</a> · <a href="{up}city-trip-cost.html">Canadian city trip calculator</a></footer></body></html>''',
                                  encoding='utf-8')
    return canonical


def write_results(stage, tool):
    directory = stage/'results'
    archive = json.loads((stage/'data/nl-gas-history.json').read_text())
    prices = json.loads((stage/'data/prices.json').read_text())
    nb = next(s for s in prices['sources'] if s['id']=='nb')
    regular, diesel = (next(r for r in nb['prices'] if r['fuel']==grade) for grade in ('regular','diesel'))
    effective = regular['effective_date']
    nb_title = 'New Brunswick regular gasoline and diesel price caps'
    nb_summary = (f"On {effective}, the published self-serve caps were {regular['max']:.1f}¢/L for regular "
                  f"gasoline and {diesel['max']:.1f}¢/L for diesel under the standard delivery allowance.")
    nl_title = 'Historical gasoline price caps by Newfoundland and Labrador zone'
    editions = archive['editions']
    days = sorted(editions)
    zones = archive['zones']
    nl_summary = (f"Compare tax-inclusive maximum prices for regular self-serve unleaded gasoline on "
                  f"{len(days):,} published dates from {days[0]} to {days[-1]} across {len(zones)} geographic series.")
    results = [(NB_SLUG, nb_title, nb_summary), (NL_SLUG, nl_title, nl_summary)]
    cards = ''.join(f'<section><h2><a href="{slug}/">{title}</a></h2><p>{summary}</p></section>'
                    for slug, title, summary in results)
    urls = [result(directory, tool, '', 'Atlantic fuel price records',
                   'Find the latest saved New Brunswick limits or compare Newfoundland and Labrador’s historical pricing zones.', cards)]
    rows = ''.join(f'<tr><th scope="row">{name}</th><td>{r["max"]:.1f}¢/L</td><td>${r["max"]*0.5:.2f}</td></tr>'
                   for name, r in [('Regular gasoline', regular),('Ultra-low sulphur diesel',diesel)])
    retained = (' The last retrieval failed. This is the previous successful capture.' if nb['status']!='ok' else '')
    urls.append(result(directory, tool, NB_SLUG, nb_title, nb_summary,
        f'''<section><h2>What could a 50-litre fill cost?</h2>
<div class="table-wrap"><table><caption>Standard delivery allowance, HST included</caption><thead><tr><th>Self-serve fuel</th><th>Maximum per litre</th><th>50 litres at the cap</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>Multiply the cents-per-litre limit by 50 and divide by 100 to get dollars. A station may charge less. The board lists a separate motor-fuel delivery allowance for Grand Manan.</p>
<p><a href="../../?price={regular['id']}#price">Change the fill size or trip distance</a>.</p></section>
<section><h2>Price schedule and effective date</h2><p>Effective {effective}. Last successful check {escape(nb['checked_at'][:10])}.{retained}
The official schedule can change between checks. <a href="{escape(nb['url'],quote=True)}">Read the board’s dated price schedule</a> · <a href="https://nbeub.ca/petroleum">Check current and historical limits</a>.</p></section>'''))
    latest = days[-1]
    headers = '<thead><tr><th>Zone</th><th>Geographic area in the archive</th><th>Maximum (¢/L)</th></tr></thead>'
    rows = ''.join(f'<tr><td>{escape(z["zone"])}</td><th scope="row">{escape(z["area"])}</th><td>{v:.1f}</td></tr>'
                   if v is not None else f'<tr><td>{escape(z["zone"])}</td><th scope="row">{escape(z["area"])}</th><td>Unavailable</td></tr>'
                   for z,v in zip(zones,editions[latest]))
    choices = ''.join(f'<option value="{day}">{day}</option>' for day in reversed(days))
    urls.append(result(directory, tool, NL_SLUG, nl_title, nl_summary,
        f'''<section><label for="edition">Published price date</label><select id="edition" disabled>{choices}</select>
<div class="table-wrap"><table><caption id="table-date">Maximum regular self-serve gasoline prices on {latest}</caption>{headers}<tbody id="zone-prices">{rows}</tbody></table></div>
<p id="history-status" role="status"></p><noscript>Enable JavaScript to change dates, or download the complete provincial workbook below.</noscript></section>
<section><h2>How to read these limits</h2><p>Each column in the original workbook has a zone number and geographic area. Zone 11 has separate columns for its earlier and later coverage. A missing price stays unavailable. Each figure is a published maximum in Canadian cents per litre including applicable taxes. Fuel bought at a station could have cost less.</p>
<p>The workbook ends in January 2019. For a price in force today, check the <a href="https://www.pub.nl.ca/">Board of Commissioners of Public Utilities</a>.</p>
<p>Source checked {escape(archive['checked_at'])}. Newfoundland and Labrador Department of Natural Resources, Energy Economics Division, with prices set by the Board of Commissioners of Public Utilities.
<a href="{escape(archive['landing'],quote=True)}">Provincial data catalogue and open licence</a> · <a href="{escape(archive['source'],quote=True)}">Original regular self-serve workbook</a> · <a href="../../data/nl-gas-history.json">Download the zone histories as JSON</a>.</p></section>
<script type="module" src="../../nl-history.mjs"></script>'''))
    if (stage / 'nsw/index.html').is_file():
        urls.append('https://coolcode.ca' + tool['url'] + 'nsw/')
    if (stage / 'gas-detour/index.html').is_file():
        urls.append('https://coolcode.ca' + tool['url'] + 'gas-detour/')
    root = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in urls:
        ET.SubElement(ET.SubElement(root, 'url'),'loc').text = url
    ET.ElementTree(root).write(stage/'sitemap.xml',encoding='utf-8',xml_declaration=True)
