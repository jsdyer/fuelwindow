import {DEFAULTS, amount, compare, fillCents, freshness, fuelName, indexEdition, matching, startingPair} from './model.mjs';

const $ = id => document.getElementById(id);
const count = new Intl.NumberFormat('en-AU');
const dollars = new Intl.NumberFormat('en-AU', {minimumFractionDigits:2, maximumFractionDigits:2});
const cents = new Intl.NumberFormat('en-AU', {minimumFractionDigits:1, maximumFractionDigits:2});
const dollarsFor = n => 'A$' + dollars.format(n / 100);
const updated = date => 'Price updated ' + date;
const controls = {q:$('q'), fuel:$('fuel'), litres:$('litres'), consumption:$('consumption')};
const sides = ['a','b'];
let byFuel, matches, pair, offset, litres;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function message(id, text) {
  $(id).textContent = text;
  $(id).hidden = !text;
}

function stationCard(side) {
  const card = element('section', undefined, 'station');
  const label = element('label', 'Station ' + side.toUpperCase());
  label.htmlFor = 'station-' + side;
  const select = element('select');
  select.id = label.htmlFor;
  select.addEventListener('change', () => {
    chooseStation(sides.indexOf(side), byFuel.get(controls.fuel.value).get(select.value));
  });
  const price = element('strong');
  price.id = 'price-' + side;
  const fill = element('strong');
  fill.id = 'fill-' + side;
  const total = element('div', undefined, 'cost');
  total.append(element('span','Fill'), fill);
  const address = element('p', undefined, 'address');
  address.id = 'address-' + side;
  const date = element('small');
  date.id = 'updated-' + side;
  card.append(label, select, price, total, address, date);
  $('stations').append(card);
}

function chooseStation(index, station) {
  if (station === pair[1-index]) pair[1-index] = pair[index];
  pair[index] = station;
  refreshTotals();
}

function refreshMatches() {
  matches = matching(byFuel.get(controls.fuel.value), controls.q.value);
  pair = startingPair(matches);
  offset = 0;
  $('empty').hidden = !!matches.length;
  $('comparison').hidden = $('directory').hidden = $('jump').hidden = !matches.length;
  $('matches').textContent = count.format(matches.length) + (matches.length===1 ? ' station' : ' stations');
  const options = document.createDocumentFragment();
  for (const row of matches) {
    options.append(new Option(row.name + ' · ' + row.address, row.code));
  }
  $('station-a').replaceChildren(options.cloneNode(true));
  $('station-b').replaceChildren(matches.length > 1 ? options : new Option('No second station',''));
  $('station-b').disabled = matches.length < 2;
  refreshTotals();
}

function refreshTotals() {
  litres = amount(controls.litres.value, 100000);
  controls.litres.setAttribute('aria-invalid', String(!litres));
  message('amount-error', litres ? '' : 'Enter 0.01 to 100,000 litres with up to two decimal places.');
  if (!matches.length) return;
  for (const [index, side] of sides.entries()) {
    const row = pair[index];
    $('station-'+side).value = row?.code || '';
    $('price-'+side).textContent = row ? cents.format(row.cents) + '¢' : '—';
    $('fill-'+side).textContent = row && litres ? dollarsFor(fillCents(row.cents, litres)) : '—';
    const place = $('address-'+side);
    if (row) place.replaceChildren(element('b',row.name),row.address);
    else place.textContent = 'Try another search to compare two stations.';
    $('updated-'+side).textContent = row ? updated(row.updated) : '';
  }
  $('fill-label').textContent = litres ? count.format(litres)+' L fill' : 'Fill comparison';
  refreshSavings();
  renderList();
}

function refreshSavings() {
  const use = amount(controls.consumption.value, 200);
  controls.consumption.setAttribute('aria-invalid', String(!use));
  message('consumption-error', use ? '' : 'Enter 0.01 to 200 L/100 km with up to two decimal places.');
  const cost = compare(pair[0],pair[1],litres,use);
  $('gap').textContent = cost ? dollarsFor(cost.saving) : '—';
  $('saving-label').textContent = !litres ? 'Check your fill amount' :
    !cost ? 'One matching station' :
    !cost.cheaper ? 'Same estimated cost' : 'Station ' + cost.cheaper + ' saves';
  const km = cost?.km;
  const distance = km > 0 && km < .1 ? 'less than 0.1 km' :
    km > 0 ? 'about '+count.format(Math.round(km*10)/10)+' km' : '';
  $('break-even').textContent = !cost || !use ? '' :
    km === 0 ? 'No saving to offset a detour.' :
    'Driving '+distance+' extra would use up this saving.';
}

function renderList() {
  const rows = document.createDocumentFragment();
  const end = Math.min(offset + DEFAULTS.pageSize, matches.length);
  for (const station of matches.slice(offset,end)) {
    const item = element('li');
    const name = element('div', undefined, 'place');
    name.append(element('b', station.name), element('span',station.address),
      element('small',updated(station.updated)));
    const price = element('div', undefined, 'quote');
    price.append(element('b',cents.format(station.cents) + '¢/L'),
      element('span',litres ? dollarsFor(fillCents(station.cents,litres))+' fill' : '—'));
    const actions = element('div', undefined, 'pick');
    for (const [index, side] of sides.entries()) {
      const selected = pair[index] === station;
      const button = element('button', (selected ? '✓ ' : 'Set ')+side.toUpperCase());
      button.type = 'button';
      button.setAttribute('aria-label', (selected ? 'Selected as ' : 'Set as ') + side.toUpperCase() + ' · ' + station.name);
      button.disabled = selected || matches.length === 1;
      button.addEventListener('click', () => {
        chooseStation(index, station);
        $('station-'+side).focus({preventScroll:true});
        $('comparison').scrollIntoView({block:'start'});
      });
      actions.append(button);
    }
    item.append(name,price,actions);
    rows.append(item);
  }
  $('results').replaceChildren(rows);
  $('range').textContent = count.format(offset+1)+'–'+count.format(end)+' of '+count.format(matches.length);
  $('previous').disabled = offset===0;
  $('next').disabled = end===matches.length;
}

async function read(url) {
  const response = await fetch(url, {credentials:'omit', cache:'no-store', signal:AbortSignal.timeout(12000)});
  if (!response.ok) throw new Error('Unavailable');
  return response.json();
}

async function init() {
  const [snapshot, receipts] = await Promise.all([
    read('../data/nsw.json'), read('../api-health.json').catch(() => null)
  ]);
  byFuel = indexEdition(snapshot);
  const params = new URLSearchParams(location.search);
  const codes = [...byFuel.keys()].sort();
  for (const code of codes) controls.fuel.append(new Option(fuelName(code), code));
  const requested = params.get('fuel')?.trim().toUpperCase();
  const initial = byFuel.has(DEFAULTS.fuel) ? DEFAULTS.fuel : codes[0];
  controls.fuel.value = byFuel.has(requested) ? requested : initial;
  if (requested && !byFuel.has(requested))
    message('fuel-note','The linked fuel is unavailable. Showing '+fuelName(initial)+'.');
  controls.q.value = params.get('q') ??
    (matching(byFuel.get(controls.fuel.value), DEFAULTS.suburb).length ? DEFAULTS.suburb : '');
  controls.litres.value = DEFAULTS.litres;
  controls.consumption.value = DEFAULTS.consumption;
  $('coverage').textContent = 'FuelCheck · ' + count.format(snapshot.stationCount) + ' stations';
  $('inclusion').textContent = count.format(snapshot.priceCount)+' prices across '+count.format(codes.length)+
    ' per-litre fuel grades. ' + (snapshot.sourcePrices > snapshot.priceCount
      ? count.format(snapshot.sourcePrices - snapshot.priceCount)+' records omitted because their fuel code, unit or price details could not be verified.' : '');
  $('checked').textContent = 'Checked ' + new Intl.DateTimeFormat('en-AU',{
    day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:'UTC'
  }).format(new Date(snapshot.checkedAt))+' UTC';
  const setWarning = () => message('warning', freshness(snapshot.checkedAt, receipts));
  setWarning();
  setInterval(setWarning, 60000);
  sides.forEach(stationCard);
  controls.q.addEventListener('input',refreshMatches);
  controls.fuel.addEventListener('change', () => { message('fuel-note',''); refreshMatches(); });
  controls.litres.addEventListener('input',refreshTotals);
  controls.consumption.addEventListener('input',refreshSavings);
  $('all').addEventListener('click', () => {
    controls.q.value = '';
    refreshMatches();
    controls.q.focus();
  });
  for (const [id,delta] of [['previous',-1],['next',1]]) {
    $(id).addEventListener('click', () => {
      offset += delta * DEFAULTS.pageSize;
      renderList();
      $('directory-title').tabIndex = -1;
      $('directory-title').focus();
      $('directory').scrollIntoView({block:'start'});
    });
  }
  refreshMatches();
  $('workspace').hidden = false;
}

init().catch(() => {
  $('checked').textContent = 'Prices unavailable';
  message('warning','The saved NSW edition could not be loaded or verified. Try again later or check the official FuelCheck site.');
});
