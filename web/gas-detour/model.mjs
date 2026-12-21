import {finite, tripFuel} from '../model.mjs';

export const fields = {
  near: [0.1, 1000], far: [0.1, 1000], litres: [0.1, 100000],
  consumption: [0.1, 200], km: [0, 100000], minutes: [0, 1440], hourly: [0, 10000],
};

export function inputs(raw) {
  return Object.fromEntries(Object.entries(fields).map(([key, [min, max]]) => {
    const value = raw[key];
    if (typeof value !== 'number' && typeof value !== 'string') throw new Error('Missing ' + key);
    return [key, finite(value, min, max)];
  }));
}

// Compare the same useful volume at both stops. Replace the extra fuel burned
// at the detour price. Keep amounts unrounded until the comparison is complete.
export function compare(raw) {
  const {near, far, litres, consumption, km, minutes, hourly} = inputs(raw);
  const extra = tripFuel(km, consumption);
  const gross = (near - far) * litres / 100;
  const driving = extra * far / 100;
  const cash = gross - driving;
  const time = minutes * hourly / 60;
  const net = cash - time;
  return {
    extra, gross, driving, cash, time, net,
    distanceLimit: gross >= 0 ? gross / (far * consumption / 10000) : null,
    minuteLimit: hourly && cash >= 0 ? cash * 60 / hourly : null,
    priceLimit: (near * litres - time * 100) / (litres + extra),
  };
}

export function sourceWarning(source, staleHours, now = Date.now()) {
  const checked = Date.parse(source.checked_at);
  if (source.status !== 'ok') {
    const date = source.last_attempt_at?.slice(0, 10);
    return 'Update failed' + (date ? ' on ' + date : '') + '. Showing the last verified figures.';
  }
  if (!Number.isFinite(checked) || now - checked > staleHours * 3600000) {
    return 'Source check overdue. Confirm the latest price before driving.';
  }
  return '';
}

export function shareHash(raw) {
  return '#v1=' + Object.values(inputs(raw)).join(',');
}

export function readShare(hash) {
  if (!hash.startsWith('#v1=') || hash.length > 200) return null;
  const values = hash.slice(4).split(',');
  const keys = Object.keys(fields);
  if (values.length !== keys.length || !values.every(v => /^\d+(\.\d+)?$/.test(v))) return null;
  try {
    return inputs(Object.fromEntries(keys.map((key, i) => [key, values[i]])));
  } catch {
    return null;
  }
}
