# Fuel Window

[Open Fuel Window](https://coolcode.ca/fuelwindow/) compares regulated fuel prices in Nova Scotia, Prince Edward Island and New Brunswick, calculates a fill or trip, and saves dated vehicle or heating-oil plans privately in the browser.

The amber price board separates the minimum and maximum in cents per litre. A single “Up to” panel means the publisher gives a cap only. The receipt translates those limits into Canadian dollars for the selected fill and trip. On a phone, each comparison row shows the limits and effective date together. Select **Use** to price that fuel. The pump mark in `web/pump.svg` doubles as the tab icon on the calculator and archive pages.

<!-- coolcode:guide -->
Is cheaper gas worth the drive and wait? In the gas detour calculator, compare two pump prices in cents per litre for the same grade. Enter the litres you need, fuel use, extra round-trip distance and total extra minutes including any lineup. Set the hourly value to zero for cash savings or include time to find your break-even drive and wait. Québec drivers can check the official Régie essence Québec map. Canadian city averages and Atlantic maximums are dated examples. Confirm actual pump prices before leaving. The comparison link shares your seven numbers, including the hourly value.

The Canadian city trip calculator compares the cost of the same fuel volume at two published city prices or estimates a trip at one city’s price. Enter kilometres and L/100 km. The monthly city averages come from Statistics Canada, independently of the regulated prices below.

In New Brunswick, use the self-serve regular or diesel cap for the standard delivery allowance. For older Newfoundland and Labrador prices, choose any published date in the separate 2001–2019 archive and compare the zone rows. Fuel Window includes all six Nova Scotia pricing zones for self-serve regular gasoline and diesel; PEI adds self/full-serve regular, mid-grade, premium and diesel plus the after-tax furnace-oil maximum. Prices are official regulated limits, not live station quotes or forecasts. Editions and successful check dates are separate. Enter litres, distance and consumption to estimate a budget; optional saved plans retain their original source edition and can be exported/imported as JSON. Calculations and saved plans stay in your browser. The latest-price sources are checked twice daily and an unavailable source retains its prior good prices with a visible warning.

In **Compare two vehicles**, enter both rates in L/100 km or select saved vehicle plans. Set one trip distance and one price edition. Choose regulated limits, a price from a saved plan, a monthly city average for self-serve regular gasoline or your own CAD per litre. Both vehicles must use the same grade. Car Bench can open a pair with the latest published Canadian combined ratings. The comparison leaves your saved plans unchanged.

For New South Wales, search Parramatta by postcode 2150 or type two postcodes such as 2150, 2151. Choose the same fuel for two stations. Change the fill volume to see how much you could save in Australian dollars and how far you could drive before the extra fuel would cost that much. Check the saved date and confirm the pump price with FuelCheck.
<!-- /coolcode:guide -->

[Canadian city trip fuel cost](https://coolcode.ca/fuelwindow/city-trip-cost.html) uses up to 24 published months of regular, self-serve unleaded gasoline observations from [Statistics Canada table 18-10-0001-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000101). It excludes the Canada aggregate and preserves the combined reporting areas as published. Select a month, enter the entire trip distance and use one or two city prices. Each price applies to all litres of the trip in its own scenario. The calculator uses scenario prices and an entered distance; it does not look up routes or station prices.

The city refresh checks the full monthly sequence and keeps each StatCan vector tied to one city across downloads. Lost series, ambiguous labels and shorter histories retain the previous snapshot and its original check date. Explicitly suppressed values remain unavailable.

## Atlantic price records

[New Brunswick regular gasoline and diesel price caps](https://coolcode.ca/fuelwindow/results/new-brunswick-gas-diesel-prices/) shows the effective date, two self-serve maximum total prices including HST and the cost of a 50-litre fill. The board’s standard delivery allowance applies to those figures. Grand Manan has a different delivery allowance. Follow the linked dated schedule for its terms. [New Brunswick Energy and Utilities Board](https://nbeub.ca/petroleum)

[Historical Newfoundland and Labrador gasoline price limits](https://coolcode.ca/fuelwindow/results/newfoundland-labrador-gas-price-history/) contains regular, self-serve gasoline limits on all 703 price dates from October 15, 2001 through January 31, 2019. The 28 published columns retain the original zone labels and geographic descriptions, including two different historical Zone 11 areas. Blank and N/A entries display as unavailable. The archive is a separate dataset from the current trip inputs. [Provincial catalogue and Open Government Licence](https://opendata.gov.nl.ca/public/opendata/page/?id=501&page-id=datasetdetails)

## Sources and meanings

- [Nova Scotia Energy Board prices and zone map](https://nserbt.ca/nseb/mandates/gasoline-diesel-pricing/gasoline-diesel-prices-zone-map): six zones, regular and ultra-low sulphur diesel, self-serve minimum/maximum cents per litre. [Official historical orders](https://nserbt.ca/nseb/mandates/gasoline-diesel-pricing/historical-prices) cover earlier periods.
- [PEI IRAC current petroleum prices](https://irac.pe.ca/petrol/current-petroleum-prices/): pump prices include taxes; furnace oil uses **Maximum Price (After Tax)**. Gasoline, diesel and furnace-oil adjustments normally take effect Tuesday and Friday at 00:01. Propane has a different schedule/tax basis and is excluded.
- PEI pump prices are accepted only with the reviewed fuel grade and minimum/maximum column order. Each regulated price is checked against its own previous effective date so a newer oil date cannot mask an older pump price.
- Source `effective_date` is the date on the publisher's table. `checked_at` advances only after successful HTTP retrieval and complete validation. `last_attempt_at` records failed attempts separately. Money is CAD.
- IRAC arrow changes describe self-serve **minimums** or the furnace-oil **maximum**, labelled in the UI. Other price changes compare maximums between distinct editions actually collected. No historical change is inferred before an earlier capture exists.
- Maximum-only furnace oil has `min: null`, not zero. Station, delivery and service charges can differ. Trip fuel is `km × L/100 km / 100`; costs multiply litres by cents per litre / 100.

The initial capture contains 21 rows from November 24, 2026. Future counts derive from data. The collector keeps 120 distinct editions per source, with capture dates; saved personal plans retain selected evidence independently. HTML table adapters avoid downloading PDFs every refresh; historical PDF orders are linked for deeper history. We do not claim complete historical coverage.

## Privacy

The page fetches public JSON from its own path. An optional [Car Bench pair](https://coolcode.ca/fuelwindow/#cars=2025.82a3d3f5ee6e9cb8,2025.342f0a171150910c) includes two public model years and IDs in the fragment. The browser fetches the public Car Bench index and the matching year files on CoolCode. Older links may fail if the models disappear. The selected ratings come from that current snapshot. Driving mix, multipliers and ownership costs stay in Car Bench. Visitor inputs never go to fuel providers. Only clicking Save writes to `coolcode:fuelwindow:plans` in localStorage. Refreshes preserve saves; private browsing, storage restrictions or clearing site data may remove them. Export JSON backups. Import validates bounded size/schema/numbers; older coverage remains readable. Clear saved removes only this app's records. Shared CoolCode metrics/report controls retain their existing behaviour.

The existing twice-daily refresh runs `scripts/city_prices.py` separately from the regulated price collector. It reads the complete official CSV archive and replaces only `web/data/city-prices.json` after validating period, grade, units, city vector IDs and values. A failed download marks this edition retained and preserves its successful check and observation dates. Missing observations remain absent from that month’s choices. The published `edition` is the price month; `checked_at` records the last successful retrieval and `city_count` counts areas with a price in that edition.

## Expand or customize

For `/fuelwindow/gas-detour/`, edit the example in the `detour` section of `web/config.json` (near and far in CAD cents per litre, extra km, total extra minutes and hourly CAD). It reuses the main litres, consumption and stale-check settings. `scripts/detour_page.py` reads the existing offline city and regulator snapshots. New city rows with latest-month values and road fuel rows appear automatically. Follow the price refresh and deployment steps below, then check that the latest editions appear in the benchmark selector. Verify the official [Québec station map](https://regieessencequebec.ca/) link when reviewing sources.

`web/gas-detour/model.mjs` contains the field bounds and math. The calculator subtracts extra driving fuel at the second pump price, then optional time. Limits round down to one decimal. Sharing uses a URL fragment with fixed numeric inputs, independent of future price changes. Following a regulated maximum from Fuel Window passes only its public row ID. Test with `node --test tests/*.test.mjs`, `python3 -m unittest discover -s tests -v`, `python3 scripts/build.py` and `python3 tests/browser_smoke.py`.

The trip comparison derives regulated dates from current and retained records, and city months from the Statistics Canada snapshot. It multiplies the unrounded difference in litres by each common price bound. The gap can differ by a cent from subtracting rounded totals. A ceiling gives only the difference at that ceiling. The example uses 100 km, 6 and 8 L/100 km, and an editable manual price of $1.50/L in `web/index.html`. A Car Bench pair starts at the configured trip distance. To add another compatible vehicle grade, verify published coverage, update the mapping in `web/vehicle-model.mjs` and Car Bench’s `tripPairs`, then run both projects’ checks and publish Fuel Window first.

1. Edit `web/config.json` for default price ID, litres, distance, consumption, saved-plan limit (up to 100) and stale-check hours. Every published row becomes an option automatically; defaults do not limit coverage. Visitor vehicle names and valid numeric inputs are accepted within the displayed bounds.
2. Edit `config/sources.json` for official URL, adapter, expected row count, download/time limits and retained-edition limit. Add jurisdictions by implementing a parser in `scripts/refresh.py`, registering it in `ADAPTERS`, and adding fixtures/failure tests. Never reuse another source's date or treat a maximum as a range.
3. Install Poppler (`poppler-utils` on Ubuntu) for its `pdftotext` executable, then run `python3 scripts/refresh.py`. Failed sources retain their old prices/check times with `status: retained`; initial failure without a capture aborts. Review `web/data/prices.json`. `--fixture-dir` is available for explicit offline experiments only.
4. Run the checks below, commit source/config/data to `main`, and verify Pages plus live data. Catalogue/coverage changes also follow the [CoolCode lifecycle](https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/tool-lifecycle.md).

For the fixed NL archive, run `python3 scripts/nl_archive.py` to download the official workbook and rebuild the compact JSON. The importer checks the workbook’s product, unit, coverage and geographic columns. Review any revised archive edition before changing the validated coverage. The twice-daily workflow refreshes the active price sources.

## NSW FuelCheck

[Compare Parramatta’s U91 prices](https://coolcode.ca/fuelwindow/nsw/?q=2150&fuel=U91)

[NSW Fair Trading’s FuelCheck directory](https://data.nsw.gov.au/data/dataset/fuel-check) provides the station data obtained through the [NSW Fuel API](https://api.nsw.gov.au/Product/Index/22). Fuel Window adapts station names, codes, brands, addresses, per-litre prices and change stamps. The adapted data carries [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The NSW results are shown separately from Canadian regulated prices. Search terms, station choices and calculations stay in the browser. Opening a link with a query includes those parameters in the page request.

A daily snapshot can miss price changes. FuelCheck’s change stamp has no explicit time zone. The collection time is in UTC. Prices are Australian cents per litre. Each fill is rounded to the nearest Australian cent before subtraction. Extra distance is round-trip additional driving, assuming the chosen consumption rate and the cheaper station price, with no allowance for time, tolls or wear. Confirm the grade and price on [FuelCheck](https://www.fuelcheck.nsw.gov.au/) before travelling.

- Set the starting location, grade, litres, consumption and page size in `DEFAULTS` in `web/nsw/model.mjs`. Search accepts other places and the station options come from the edition. Change the default query for a shared link with `?q=2150&fuel=U91`.
- In this repository’s **Settings → Secrets and variables → Actions**, add `NSW_FUEL_API_KEY` and `NSW_FUEL_API_SECRET` from the same approved Fuel app. Use the two raw fields. Only the collection step receives them. The token and combined header are generated there and discarded.
- Run **Actions → Check NSW FuelCheck → Run workflow** on main to validate a replacement. The scheduled check runs daily at 20:11 UTC. It skips recent successful editions under 12 hours old and pauses after a rejected pair until a manual retry. The collector uses one OAuth request and one NSW-only v1 statewide price request, with no incremental feed.
- The collector joins station and price records by code and includes only per-litre fuel codes confirmed in NSW’s March 2026 price history. It excludes unpriced records and products with unverified units. Missing or duplicate identifiers, malformed rows, future dates, old or incomplete editions and sudden coverage losses are checked before publication. Small exclusions are counted in `excluded`. Limits in `scripts/fuelcheck.py` include minimum coverage of 1,500 priced stations and 4,000 prices. When adapting these limits, test the new coverage with offline fixtures first.
- A failed check updates [the paired receipt](https://coolcode.ca/fuelwindow/api-health.json), retains [the last verified edition](https://coolcode.ca/fuelwindow/data/nsw.json) with its original date and flags the run. Compare both receipt times against `checkedAt` in the edition. The page warns after 42 hours. Pages publishes from main after the check finishes. Bot updates and Canadian refreshes share a queue and a superseded build cannot replace a newer edition.

## Checks, schedule and operations

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
CHROMIUM_PATH=/usr/bin/google-chrome python3 tests/browser_smoke.py
```

Builds are offline, publishing only `web/` to ignored `dist/`. HTML, CSS, imports and JSON URLs share a content-derived version to avoid stale caches. Tests cover source fixtures, failure retention, cost calculations, coverage, safe imports, browser persistence and mobile layout.

`.github/workflows/pages.yml` checks Canadian sources at **07:19 and 19:19 UTC daily**, with `workflow_dispatch`. Push/PR builds use committed snapshots without network collection. Scheduled/manual runs validate, commit `web/data`, and deploy in the same workflow; they do not rely on a bot commit triggering another run. `.github/workflows/schedule-guard.yml` renews only the two declared collectors and itself. Canadian prices require no credentials.

Probe `/fuelwindow/data/prices.json`: inspect each `sources[].checked_at` (warn after 48 hours), `sources[].status`, `row_count` and `prices[].effective_date`. Top-level attempt time is not successful freshness. Also probe <code>/fuelwindow/data/city-prices.json</code> for a last successful <code>checked_at</code> within 48 hours, a positive <code>city_count</code> and status <code>ok</code>. Its observation <code>edition</code> advances monthly. Register the workflow/guard with the central watchdog; a selected-repository GitHub App installation must include this repo.

## Ready-to-use example

[PEI Gas Prices and Fill-Up Calculator](https://coolcode.ca/fuelwindow/pei-fill-up.html) opens this scenario in the same tool. Estimate a 45-litre fill with the latest retained PEI regular self-serve gasoline price. Check the effective date and range before comparing it with a posted pump price or changing the amount you need.
