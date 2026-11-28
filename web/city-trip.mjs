import {tripFuel, money} from './model.mjs';

const data = JSON.parse(document.querySelector('#city-data').textContent);
const form = document.querySelector('#trip-form');
const month = form.querySelector('#trip-month');
const first = form.querySelector('#first-city');
const second = form.querySelector('#second-city');
for (const value of [...data.months].reverse()) month.add(new Option(value, value));

function setCities() {
  const choices = data.cities.filter(city => city.prices[month.value] != null);
  const previousFirst = first.value;
  const previousSecond = second.value;
  first.replaceChildren();
  second.replaceChildren(new Option('One city only', ''));
  for (const city of choices) {
    first.add(new Option(city.city, city.id));
    second.add(new Option(city.city, city.id));
  }
  const initial = choices.find(city => city.city === 'Halifax, Nova Scotia') ?? choices[0];
  first.value = choices.some(city => city.id === previousFirst) ? previousFirst : initial.id;
  if (choices.some(city => city.id === previousSecond)) second.value = previousSecond;
  refresh();
}

function refresh() {
  const totals = form.querySelector('#trip-options');
  const volume = form.querySelector('#fuel-used');
  const message = form.querySelector('#trip-message');
  totals.replaceChildren();
  volume.textContent = '';
  let litres;
  try {
    litres = tripFuel(form.querySelector('#km').value, form.querySelector('#efficiency').value);
  } catch (error) {
    message.textContent = error.message;
    return;
  }
  volume.textContent = litres.toLocaleString('en-CA', {maximumFractionDigits: 3}) + ' L of gasoline for the distance entered.';
  const options = [first.value];
  if (second.value && second.value !== first.value) options.push(second.value);
  for (const id of options) {
    const city = data.cities.find(item => item.id === id);
    const cents = city.prices[month.value];
    const card = document.createElement('article');
    const name = document.createElement('span');
    const cost = document.createElement('strong');
    const price = document.createElement('small');
    name.textContent = city.city;
    cost.textContent = money(litres * cents / 100);
    price.textContent = cents.toFixed(1) + '¢/L · ' + month.value;
    card.append(name, cost, price);
    totals.append(card);
  }
  message.textContent = options.length === 2
    ? 'Each estimate assumes every litre costs the selected city average. Your actual route may cost more or less than either example.'
    : 'The estimate assumes every litre costs this city’s monthly average.';
}
form.addEventListener('submit', event => event.preventDefault());
month.addEventListener('change', setCities);
for (const control of [first, second, form.querySelector('#km'), form.querySelector('#efficiency')]) {
  control.addEventListener('input', refresh);
}
setCities();
form.hidden = false;
