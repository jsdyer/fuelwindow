import { costs, finite, fuelName } from './model.mjs';

const gradeCodes = new Map([['X','regular'], ['Z','premium'], ['D','diesel']]);
export const motorGrades = Object.keys(fuelName).filter(key => key !== 'furnace');

export function readPair(fragment) {
  if (!/^#cars=\d{4}\.[a-f0-9]{16},\d{4}\.[a-f0-9]{16}$/.test(fragment)) throw Error('Invalid vehicle link.');
  const refs = fragment.slice(6).split(',').map(ref => {
    const [year, id] = ref.split('.');
    return {year:Number(year), id};
  });
  if (refs[0].id === refs[1].id) throw Error('Choose two different vehicles.');
  return refs;
}

export function ratedVehicle(vehicle) {
  const fuel = gradeCodes.get(vehicle?.fuel);
  if (!fuel || vehicle.kind !== 'fuel' || !Number.isFinite(vehicle.combined)) {
    throw Error('Choose regular, premium or diesel vehicles without plug-in charging.');
  }
  const {year,make,model,engine,transmission,combined} = vehicle;
  const variant = [engine && engine + 'L', transmission].filter(Boolean).join(' ');
  return {
    name: `${year} ${make} ${model} ${variant}`.trim(),
    fuel, consumption:finite(combined, .1, 200)
  };
}

export function compareTrip(price, distance, first, second) {
  if (!motorGrades.includes(price.fuel)) throw Error('Choose a road fuel.');
  if (first.fuel !== second.fuel) {
    throw Error('These vehicles use different fuel grades. Choose two that use the same grade.');
  }
  if (first.fuel !== price.fuel) {
    throw Error(`Select a ${fuelName[first.fuel].toLowerCase()} price for these vehicles.`);
  }
  const km = finite(distance, 0, 100000);
  const a = costs(price, 0, km, first.consumption);
  const b = costs(price, 0, km, second.consumption);
  // Both vehicles pay the same price per litre. Price the difference in
  // fuel at each bound instead of subtracting two unrelated endpoints.
  const litres = Math.abs(a.tripLitres - b.tripLitres);
  const min = price.min === null ? null : litres * price.min / 100;
  return { a, b, litres, min, max:litres * price.max / 100,
    winner:litres === 0 ? null : a.tripLitres < b.tripLitres ? 'A' : 'B' };
}
