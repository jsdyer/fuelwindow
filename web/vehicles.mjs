import { fuelName, label, money, range } from './model.mjs';
import { motorGrades, readPair, ratedVehicle, compareTrip } from './vehicle-model.mjs';

const $ = id => document.getElementById(id);
const sides = ['a','b'];
const decimal = number => number.toLocaleString('en-CA', { maximumFractionDigits:3 });
const cents = number => decimal(Number(number)) + '¢/L';
const isRoad = row => motorGrades.includes(row.fuel);

async function getJSON(path) {
  const response = await fetch(path, {credentials:'omit', referrerPolicy:'no-referrer'});
  if (!response.ok) throw Error('Source unavailable.');
  return response.json();
}

async function carBenchPair(fragment) {
  const refs = readPair(fragment);
  const manifest = await getJSON('../carbench/data/index.json');
  const years = [...new Set(refs.map(ref => ref.year))];
  if (years.some(year => !manifest.years.some(y => y.year === year))) throw Error();
  const records = new Map(await Promise.all(years.map(async year =>
    [year, await getJSON(`../carbench/data/vehicles-${year}.json`)]
  )));
  const pair = refs.map(({year,id}) => {
    const matches = records.get(year).filter(v => v.year === year && v.id === id);
    if (matches.length !== 1) throw Error();
    return ratedVehicle(matches[0]);
  });
  if (pair[0].fuel !== pair[1].fuel) throw Error();
  return {pair, date:manifest.capturedAt.slice(0,10)};
}

export function startVehicles(snapshot, plans, initialPrice, config) {
  const regions = snapshot.sources.flatMap(s => s.prices).filter(isRoad);
  const prices = [...regions, ...snapshot.history.flatMap(h => h.prices).filter(isRoad)];
  const source = $('price-type'), region = $('vehicle-region'), date = $('vehicle-date');
  const manualGrade = $('vehicle-grade'), city = $('vehicle-city'), month = $('vehicle-month');
  const savedPrice = $('saved-price'), note = $('price-note');
  const custom = {a:$('rate-a').value, b:$('rate-b').value};
  let editions = [], saved = [], choices = [], ratings = [], cities, cityError = false;
  for (const grade of motorGrades) manualGrade.add(new Option(fuelName[grade], grade));
  for (const row of regions) region.add(new Option(label(row), row.id));
  if (isRoad(initialPrice)) {
    region.value = initialPrice.id;
    manualGrade.value = initialPrice.fuel;
  }

  function setDates() {
    const previous = date.value;
    editions = prices.filter(row => row.id === region.value)
      .filter((row, i, all) => all.findIndex(r => r.effective_date === row.effective_date) === i)
      .sort((a,b) => b.effective_date.localeCompare(a.effective_date));
    date.replaceChildren(...editions.map(r => new Option(
      `${r.effective_date} · ${range(r.min, r.max, cents)}`, r.effective_date)));
    if (editions.some(r => r.effective_date === previous)) date.value = previous;
  }

  function setCities() {
    const previous = city.value;
    const available = cities.cities.filter(c => Number.isFinite(c.prices[month.value]));
    city.replaceChildren(...available.map(c => new Option(c.city, c.id)));
    if (available.some(c => c.id === previous)) city.value = previous;
  }

  async function changeSource() {
    for (const type of ['regulated','manual','city','saved']) {
      $(type + '-fields').hidden = type !== source.value;
    }
    if (source.value === 'city' && !cities) {
      cityError = false;
      render();
      try {
        cities = await getJSON('./data/city-prices.json');
        month.replaceChildren(...[...cities.months].reverse().map(m => new Option(m,m)));
        setCities();
      } catch { cityError = true; }
    }
    render();
  }

  function priceForTrip() {
    note.textContent = '';
    if (source.value === 'manual') {
      const price = Number($('vehicle-price').value) * 100;
      if (!(price >= .1 && price <= 2000)) throw Error('Enter a price from $0.001 to $20 per litre.');
      note.textContent = `Your price · ${fuelName[manualGrade.value]} · ${cents(price)}`;
      return {fuel:manualGrade.value, min:price, max:price};
    }
    if (source.value === 'city') {
      if (cityError) throw Error('City data unavailable. Choose another price source.');
      if (!cities) throw Error('Loading city prices…');
      const price = cities.cities.find(c => c.id === city.value)?.prices[month.value];
      if (!Number.isFinite(price)) throw Error('Choose a month with a published price.');
      note.textContent = `Statistics Canada · ${city.selectedOptions[0].text} · ${month.value} · ${cents(price)} average for self-serve regular gasoline.`;
      return {fuel:'regular', min:price, max:price};
    }
    const plan = source.value === 'saved' ? saved[savedPrice.selectedIndex] : null;
    const price = plan ? plan.price : editions[date.selectedIndex];
    if (!price) throw Error('Choose a fuel price.');
    const publisher = snapshot.sources.find(s => s.prices.includes(price));
    const stale = publisher && (publisher.status !== 'ok' ||
      Date.now() - Date.parse(publisher.checked_at) > config.stale_hours * 3600000);
    const context = plan ? 'Saved plan' : publisher?.label || 'Earlier edition';
    const basis = price.min === null ? 'ceiling' : price.min === price.max ? 'fixed price' : 'range';
    note.textContent = `${label(price)} · ${price.effective_date} · ${context}. Regulated ${basis} ${range(price.min,price.max,cents)}. ` +
      (price.min === null ? 'The actual pump price may be lower.' : 'Pump prices may vary.') +
      (stale ? ' Older capture. Check the official source.' : '');
    return price;
  }

  function setPlans(plans, selected = []) {
    const old = sides.map(side => choices[$('pick-' + side).selectedIndex - 1]);
    const oldPrice = saved[savedPrice.selectedIndex];
    saved = plans.filter(p => isRoad(p.price));
    savedPrice.replaceChildren(...saved.map((p,i) => new Option(
      `${p.name} · ${label(p.price)} · ${p.price.effective_date}`, i)));
    if (saved.includes(oldPrice)) savedPrice.selectedIndex = saved.indexOf(oldPrice);
    $('saved-source').disabled = !saved.length;
    choices = [...ratings, ...saved];
    sides.forEach((side, index) => {
      const pick = $('pick-' + side);
      pick.replaceChildren(new Option('Enter fuel use',''), ...choices.map((p,i) => new Option(
        p.price ? `${p.name} · ${p.consumption} L/100 km · ${fuelName[p.price.fuel]} · ${p.price.effective_date}` : `${p.consumption} · ${p.name}`, i)));
      pick.selectedIndex = choices.indexOf(selected[index] || old[index]) + 1;
      updateVehicle(side);
    });
    if (source.value === 'saved' && !saved.length) {
      source.value = 'regulated';
      changeSource();
    } else render();
  }

  function updateVehicle(side) {
    const rating = choices[$('pick-' + side).selectedIndex - 1];
    const rate = $('rate-' + side);
    rate.readOnly = !!rating;
    rate.value = rating ? rating.consumption : custom[side];
  }

  function render() {
    const gap = $('vehicle-gap');
    if (ratings.length) {
      $('ratings-status').hidden = !sides.some(side =>
        ratings.includes(choices[$('pick-' + side).selectedIndex - 1]));
    }
    $('vehicle-totals').hidden = true;
    for (const side of sides) $('grade-' + side).textContent = '';
    try {
      const price = priceForTrip();
      const vehicles = sides.map(side => {
        const rating = choices[$('pick-' + side).selectedIndex - 1];
        const fuel = rating?.price?.fuel || rating?.fuel || price.fuel;
        const value = Number($('rate-' + side).value);
        if (!(value >= .1 && value <= 200)) {
          throw Error(`Enter fuel use for vehicle ${side.toUpperCase()} from 0.1 to 200 L/100 km.`);
        }
        const origin = rating?.price ? 'Saved plan' : rating ? 'Combined rating' : 'Assumes';
        $('grade-' + side).textContent = `${origin} · ${fuelName[fuel]}`;
        return {name:rating?.name, fuel, consumption:$('rate-' + side).value};
      });
      const km = $('vehicle-km').value;
      if (!km || Number(km) < 0 || Number(km) > 100000) throw Error('Enter a trip distance from 0 to 100,000 km.');
      const result = compareTrip(price, km, ...vehicles);
      const litres = result.litres < .001 ? 'under 0.001' : decimal(result.litres);
      const change = result.min === null
        ? `${money(result.max)} less at the ceiling`
        : `${range(result.min,result.max)} less`;
      gap.textContent = result.winner
        ? `Over ${decimal(Number(km))} km, vehicle ${result.winner} uses ${litres} L less and costs ${change}.`
        : 'Both vehicles use the same amount of fuel on this trip.';
      gap.removeAttribute('data-invalid');
      sides.forEach((side,i) => {
        const {tripLitres, tripMin, tripMax} = result[side];
        const name = vehicles[i].name || `${vehicles[i].consumption} L/100 km`;
        $('name-' + side).textContent = `${side.toUpperCase()} · ${name}`;
        $('total-' + side).textContent = `${decimal(tripLitres)} L · ${range(tripMin,tripMax)}`;
      });
      $('vehicle-totals').hidden = false;
    } catch (error) {
      gap.textContent = error.message;
      gap.setAttribute('data-invalid','');
    }
  }

  setDates();
  setPlans(plans);
  source.onchange = changeSource;
  region.onchange = () => { setDates(); render(); };
  month.onchange = () => { setCities(); render(); };
  for (const field of [date, savedPrice, manualGrade, city, $('vehicle-km'), $('vehicle-price')]) {
    field.oninput = render;
  }
  for (const side of sides) {
    $('pick-' + side).onchange = () => { updateVehicle(side); render(); };
    $('rate-' + side).oninput = e => { custom[side] = e.target.value; render(); };
  }

  let request = 0;
  async function importPair() {
    if (!location.hash.startsWith('#cars=')) return;
    const token = ++request;
    const status = $('ratings-status');
    $('vehicle-km').value = config.distance;
    status.hidden = false;
    status.textContent = 'Loading the two Canadian ratings…';
    $('vehicle-result').hidden = true;
    $('vehicles').scrollIntoView();
    try {
      const {pair, date:captured} = await carBenchPair(location.hash);
      if (request !== token) return;
      ratings = pair;
      manualGrade.value = pair[0].fuel;
      const match = regions.find(r => r.id === region.value && r.fuel === pair[0].fuel) ||
        regions.find(r => r.fuel === pair[0].fuel);
      if (match) {
        region.value = match.id;
        setDates();
      }
      source.value = match ? 'regulated' : 'manual';
      changeSource();
      status.textContent = `Car Bench · NRCan combined ratings captured ${captured}. No personal adjustments.`;
      setPlans(saved, pair);
      $('vehicle-result').hidden = false;
    } catch {
      if (request !== token) return;
      ratings = [];
      status.hidden = false;
      status.textContent = 'Could not verify both ratings. Enter the two fuel-use numbers or pick a new pair in Car Bench.';
      for (const side of sides) {
        custom[side] = '';
        $('pick-' + side).selectedIndex = 0;
      }
      setPlans(saved);
      $('vehicle-result').hidden = false;
    }
  }
  window.addEventListener('hashchange', importPair);
  importPair();
  return { setPlans };
}
