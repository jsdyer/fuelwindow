// Defaults only. Station and product choices come from the selected edition.
export const DEFAULTS = Object.freeze({
  suburb: '2150', fuel: 'U91', litres: 50, consumption: 8, pageSize: 10
});

const LABELS = new Map([
  ['U91', 'Unleaded 91'], ['P95', 'Premium 95'], ['P98', 'Premium 98'],
  ['E10', 'Ethanol blend'], ['E85', 'Ethanol blend'],
  ['DL', 'Diesel'], ['PDL', 'Premium diesel']
]);
export const fuelName = code => LABELS.has(code) ? code + ' · ' + LABELS.get(code) : code;

const fold = text => text.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '')
  .replace(/[^a-z0-9]+/g, ' ').trim();

export function indexEdition(data) {
  if (!Number.isFinite(Date.parse(data?.checkedAt)) || !Array.isArray(data.stations)
      || !data.stations.length || data.stations.length !== data.stationCount)
    throw new Error('Invalid snapshot');
  const byFuel = new Map();
  const stations = new Set();
  let count = 0;
  for (const row of data.stations) {
    const {code, name, brand, address, prices} = row;
    if (!code || stations.has(code) || !Array.isArray(prices)
        || ![code, name, address].every(s => typeof s === 'string' && s.length))
      throw new Error('Invalid station');
    stations.add(code);
    const terms = fold([brand,name,address].join(' '));
    const postcode = address.match(/\b(\d{4})(?:\s*,?\s*Australia)?\s*$/i)?.[1];
    for (const {fuel, cents, updated} of prices) {
      if (!fuel || !Number.isFinite(cents) || cents <= 0 || typeof updated !== 'string')
        throw new Error('Invalid price');
      if (!byFuel.has(fuel)) byFuel.set(fuel, new Map());
      const records = byFuel.get(fuel);
      if (records.has(code)) throw new Error('Duplicate station price');
      records.set(code, {code, name, brand, address, cents, updated, terms, postcode});
      count++;
    }
  }
  if (!byFuel.size || count !== data.priceCount) throw new Error('Incomplete snapshot');
  return byFuel;
}

export function matching(records, query) {
  const search = query.trim();
  const postcodes = /^\d{4}(?:\s*,\s*\d{4})*$/.test(search)
    ? new Set(search.split(/\s*,\s*/)) : null;
  if (search && !fold(search)) return [];
  const words = fold(search).split(' ');
  return [...records.values()]
    .filter(s => postcodes ? postcodes.has(s.postcode) : words.every(w => s.terms.includes(w)))
    .sort((a,b) => a.cents - b.cents || a.name.localeCompare(b.name) || a.code.localeCompare(b.code));
}

// Start with the lowest listed price and the next different price when available.
export function startingPair(matches) {
  const first = matches[0];
  return [first, matches.find(s => s.cents !== first.cents) ?? matches[1]];
}

export function amount(input, max) {
  const n = Number(input);
  return Number.isFinite(n) && n > 0 && n <= max && n === Math.round(n * 100) / 100 ? n : null;
}

// Round each whole fill to Australian cents before comparing. Integer scaling
// keeps a half-cent tie from rounding down due to binary floating-point error.
export function fillCents(price, litres) {
  return Math.round(Math.round(price * 100) * Math.round(litres * 100) / 10000);
}

export function compare(first, second, litres, consumption) {
  if (!first || !second || !litres) return null;
  const delta = fillCents(second.cents, litres) - fillCents(first.cents, litres);
  const saving = Math.abs(delta);
  const cheaper = delta > 0 ? 'A' : delta < 0 ? 'B' : null;
  const km = consumption ? saving * 100 / (Math.min(first.cents, second.cents) * consumption) : null;
  return {saving, cheaper, km};
}

export function freshness(checkedAt, receipts, now=Date.now()) {
  const age = now - Date.parse(checkedAt);
  const notes = [];
  if (Array.isArray(receipts)) {
    const pair = ['NSW_FUEL_API_KEY','NSW_FUEL_API_SECRET'].map(
      key => receipts.filter(r => r?.key === key)
    );
    if (pair.some(rows => rows.length !== 1)) {
      notes.push('The latest refresh status is incomplete.');
    } else if (pair.some(([r]) => r.status !== 'ok')) {
      notes.push('The latest refresh did not pass. Showing the last verified edition.');
    } else if (pair.some(([r]) => Date.parse(r.checkedAt) !== Date.parse(checkedAt)
      || Date.parse(r.lastSuccessAt) !== Date.parse(checkedAt))) {
      notes.push('The refresh report does not match this edition.');
    }
  } else {
    notes.push('The latest refresh status is unavailable.');
  }
  if (age > 42 * 3600000) notes.push('These saved prices are over 42 hours old.');
  if (!Number.isFinite(age) || age < -300000) notes.push('Check the snapshot date and your device clock.');
  if (notes.length) notes.push('Confirm the price with FuelCheck before travelling.');
  return notes.join(' ');
}
