import {money, label} from '../model.mjs';
import {fields, compare, readShare, shareHash, sourceWarning} from './model.mjs';

const $ = id => document.getElementById(id);
const data = JSON.parse($('detour-data').textContent);
const references = new Map();
const hide = id => { $(id).hidden = true; };
const show = id => { $(id).hidden = false; };
const put = (id, text) => { $(id).textContent = text; };
const number = n => n.toLocaleString('en-CA', {maximumFractionDigits: 3});
const rounded = n => Math.sign(n) * Math.round((Math.abs(n) + 1e-10) * 100) / 100;
const dollars = n => money(Math.abs(n) < .005 - 1e-10 ? 0 : rounded(n));
const limit = n => number(Math.floor(n * 10 + 1e-8) / 10);
const raw = () => Object.fromEntries(Object.keys(fields).map(key => [key, $(key).value]));
let benchmark = null;

for (const [key, [min, max]] of Object.entries(fields)) {
  $(key).min = min;
  $(key).max = max;
}

for (const group of data.groups) {
  const options = document.createElement('optgroup');
  options.label = group.month ? 'Statistics Canada · monthly average' : group.label + ' · maximum';
  for (const row of group.prices) {
    const name = group.month ? row.city : label(row);
    const price = group.month ? row.price : row.max;
    const edition = group.month ? 'monthly average for ' + group.month : 'maximum effective ' + row.effective_date;
    const title = name + ' · ' + price.toFixed(1) + '¢/L';
    references.set(row.id, {group, price, name, edition});
    options.append(new Option(title, row.id));
  }
  if (options.childElementCount) $('benchmark').append(options);
}

function renderReference() {
  const {group, name, price, edition} = references.get($('benchmark').value);
  const fuel = group.month ? ' · regular self-serve' : '';
  put('reference-note', name + fuel + ' · ' + price.toFixed(1) + '¢/L ' + edition + '. Checked ' + group.checked_at.slice(0, 10) + '.');
  put('reference-link', group.label);
  if (group.url.startsWith('https://')) $('reference-link').href = group.url;
  else $('reference-link').removeAttribute('href');
  const warning = sourceWarning(group, data.staleHours);
  put('warning', warning);
  $('warning').hidden = !warning;
}

function applyReference() {
  benchmark = references.get($('benchmark').value);
  const {group, name, price, edition} = benchmark;
  $('near').value = price;
  put('origin', 'A uses ' + name + ' ' + edition + '. ' + sourceWarning(group, data.staleHours) + ' Enter B for the same grade.');
  render();
}

function headline(basis, verdict) {
  for (const prefix of ['', 'mobile-']) {
    put(prefix + 'basis', basis);
    put(prefix + 'verdict', verdict);
  }
}

function render() {
  hide('manual-copy');
  put('copy-state', 'Shares both prices, volume, consumption, distance, minutes and hourly value.');
  const invalid = Object.keys(fields).find(key => !$(key).validity.valid);
  $('copy').disabled = Boolean(invalid);
  $('detail').hidden = Boolean(invalid);
  $('validation').hidden = !invalid;
  if (invalid) {
    const field = $(invalid);
    const name = ['near', 'far'].includes(invalid)
      ? (invalid === 'near' ? 'Nearby price' : 'Detour price') : field.closest('label').firstChild.textContent;
    put('validation', name + ' must be between ' + field.min + ' and ' + field.max + '.');
    headline('Comparison paused', 'Check your numbers');
    put('explanation', $('validation').textContent);
    return;
  }
  const values = raw();
  const {gross, extra, driving, cash, time, net, distanceLimit, minuteLimit, priceLimit} = compare(values);
  const withTime = Number(values.hourly) > 0;
  const diff = rounded(net);
  const minutes = Number(values.minutes);
  headline(withTime ? 'Detour · including time' : 'Detour · cash only',
    diff === 0 ? 'Even to the cent' : (diff > 0 ? 'Save ' : 'Spend ') + dollars(Math.abs(net)) + (diff < 0 ? ' more' : ''));
  put('explanation', withTime
    ? number(minutes) + ' extra minutes at ' + dollars(Number(values.hourly)) + '/h are worth ' + dollars(time) + '.'
    : minutes && diff > 0
      ? 'Saving this much in ' + number(minutes) + ' extra minutes works out to ' + dollars(cash * 60 / minutes) + '/h.'
      : number(minutes) + ' extra minutes. Set a value for your time to count them.');
  put('gross', dollars(gross));
  put('burn', '(' + number(extra) + ' L)');
  put('driving', dollars(-driving));
  put('cash', dollars(cash));
  put('time', dollars(-time));
  put('distance-limit', distanceLimit === null ? 'B already costs more without the drive.'
    : 'Up to ' + limit(distanceLimit) + ' extra km round trip before fuel alone uses up the discount.');
  $('minute-limit').hidden = !withTime;
  put('minute-limit', minuteLimit === null ? 'The drive already costs more than you save.'
    : 'Up to ' + limit(minuteLimit) + ' extra minutes total for driving and waiting at this distance.');
  put('price-limit', priceLimit < 0 ? 'Even free fuel at B would not cover your time.'
    : 'B must be ' + limit(priceLimit) + '¢/L or less to avoid losing money' + (withTime ? ' including time.' : '.'));
}

function fill(values, message) {
  benchmark = null;
  for (const key of Object.keys(fields)) $(key).value = values[key];
  put('origin', message);
  render();
}

function clearShare() {
  if (/^#(?:v1|limit)=/.test(location.hash)) history.replaceState(null, '', location.pathname + location.search);
}

function edit(event) {
  clearShare();
  if (event.target.id === 'near') benchmark = null;
  if (!benchmark) put('origin', 'Your comparison · use prices for the same grade.');
  render();
}

$('pumps').addEventListener('submit', event => event.preventDefault());
$('pumps').addEventListener('input', edit);
$('reset-example').addEventListener('click', () => {
  clearShare();
  fill(data.defaults, 'Example prices · replace both with your own.');
});
for (const [id, rate] of [['skip-time', 0], ['include-time', 20]]) {
  $(id).addEventListener('click', event => {
    $('hourly').value = rate;
    edit(event);
  });
}
$('benchmark').addEventListener('change', renderReference);
$('apply').addEventListener('click', () => {
  clearShare();
  applyReference();
  $('far').focus({preventScroll: true});
  $('calculator').scrollIntoView({block: 'start'});
});
$('copy').addEventListener('click', async () => {
  const url = location.origin + location.pathname + shareHash(raw());
  try {
    await navigator.clipboard.writeText(url);
    put('copy-state', 'Copied. The link uses these fixed values even if public prices change.');
  } catch {
    show('manual-copy');
    $('manual-copy').value = url;
    $('manual-copy').select();
    put('copy-state', 'Copy this link to share these fixed values.');
  }
});

const shared = readShare(location.hash);
const initial = new URLSearchParams(location.hash.slice(1)).get('limit');
if (references.has(initial)) $('benchmark').value = initial;
if (references.size) {
  renderReference();
  show('benchmarks');
}
show('calculator');
if (shared) {
  fill(shared, 'Shared comparison · fixed values. Check both pump prices.');
} else {
  const broken = location.hash.startsWith('#v1=') || (initial && !references.has(initial));
  fill(data.defaults, broken ? 'Link unavailable. Showing an example instead.' : 'Example prices · replace both with your own.');
  if (references.has(initial)) applyReference();
}
