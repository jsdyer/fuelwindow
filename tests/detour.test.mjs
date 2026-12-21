import {test} from 'node:test';
import assert from 'node:assert/strict';
import {compare, readShare, shareHash, sourceWarning} from '../web/gas-detour/model.mjs';

const base = {near: 155, far: 150, litres: 50, km: 10, consumption: 8, minutes: 12, hourly: 0};
const close = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-8, actual + ' vs ' + expected);

test('one round trip, replacement at B, separate cash and optional time', () => {
  const r = compare(base);
  close(r.extra, .8);
  close(r.gross, 2.5);
  close(r.driving, 1.2);
  close(r.net, 1.30);
  assert.equal(r.minuteLimit, null);
  const t = compare({...base, hourly: 20});
  close(t.time, 4);
  close(t.cash, r.net);
  close(t.net, -2.7);
  close(t.minuteLimit, 3.9);
  close(t.distanceLimit, 20.8333333333);
  close(t.priceLimit, 144.6850393701);
  close(compare({...base, hourly: 20, minutes: t.minuteLimit}).net, 0);
  close(compare({...base, km: t.distanceLimit}).cash, 0);
  close(compare({...base, hourly: 20, far: t.priceLimit}).net, 0);
});

test('on route, dearer pump, tie and no viable discount', () => {
  close(compare({...base,km: 0}).net, 2.5);
  close(compare({...base,km: 0,far: 155}).net, 0);
  assert.equal(compare({...base, far: 157}).distanceLimit, null);
  assert.equal(compare({...base, km: 30, hourly: 20}).minuteLimit, null);
  assert.ok(compare({...base, minutes: 120, hourly: 45}).priceLimit < 0);
  const custom = {near: 163.9, far: 161.5, litres: 64.5, consumption: 6.7, km: 4.4, minutes: 8, hourly: 15};
  close(compare(custom).cash, (163.9 * 64.5 - 161.5 * (64.5 + 4.4 * 6.7 / 100)) / 100);
});

test('shares only validated numeric inputs, without arbitrary metadata', () => {
  assert.deepEqual(readShare(shareHash({...base,station: 'private'})), base);
  for (const bad of ['', '#v2=1', '#v1=150,120,25,,2,1,10', '#v1=150,120,25,8,2,1,Infinity', '#v1=150,120,25,8,2,1,10,2']) {
    assert.equal(readShare(bad), null);
  }
  for (const invalid of [{km: -1}, {litres: 0}, {far: ''}, {hourly: null}, {near: Infinity}, {minutes: 1441}]) {
    assert.throws(() => compare({...base, ...invalid}));
  }
});

test('retained records and overdue source checks are clearly distinguished', () => {
  const fresh = {status: 'ok', checked_at: '2026-01-01T12:00:00Z'};
  const now = Date.parse(fresh.checked_at);
  assert.equal(sourceWarning(fresh, 48, now + 48 * 3600000), '');
  assert.match(sourceWarning(fresh, 48, now + 48 * 3600000 + 1), /overdue/);
  assert.match(sourceWarning({...fresh, status:'retained', last_attempt_at: '2026-01-02T12:00:00Z'}, 48, now), /failed on 2026-01-02/);
});
