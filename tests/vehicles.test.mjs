import test from 'node:test';
import assert from 'node:assert/strict';
import { compareTrip, readPair, ratedVehicle } from '../web/vehicle-model.mjs';
import { range, money } from '../web/model.mjs';

const price = {fuel:'regular',min:150,max:150};
const a = {fuel:'regular',consumption:6};
const b = {fuel:'regular',consumption:8};
test('two vehicles at a single price for the same trip', () => {
  const result = compareTrip(price,100,a,b);
  assert.equal(result.a.tripMin,9);
  assert.equal(result.b.tripMax,12);
  assert.equal(result.winner,'A');
  assert.equal(result.litres,2);
  assert.equal(range(result.min,result.max),'$3.00');
  assert.equal(compareTrip(price,0,a,b).winner,null);
  assert.equal(compareTrip(price,100,a,a).winner,null);
  assert.throws(() => compareTrip(price,'',a,b));
});
test('NS Zone 1 regular, Dec 11 2026, computes each gap from the same endpoint', () => {
  const result = compareTrip({...price,min:151.7,max:154.7},250,
    {...a,consumption:7.4}, {...b,consumption:5.6});
  assert.equal(result.winner,'B');
  assert.equal(result.a.tripLitres,18.5);
  assert.equal(result.b.tripLitres,14);
  assert.equal(range(result.a.tripMin,result.a.tripMax),'$28.06 – $28.62');
  assert.equal(range(result.b.tripMin,result.b.tripMax),'$21.24 – $21.66');
  assert.equal(range(result.min,result.max),'$6.83 – $6.96');
});
test('a ceiling never invents a lower price or an actual station saving', () => {
  const result = compareTrip({...price,min:null},100,a,b);
  assert.equal(result.min,null);
  assert.equal(money(result.max),'$3.00');
  assert.equal(range(result.a.tripMin,result.a.tripMax),'Up to $9.00');
});
test('only matching road fuel grades can share a price', () => {
  assert.throws(() => compareTrip(price,100,{...a,fuel:'diesel'},b), /different fuel grades/);
  assert.throws(() => compareTrip({...price,fuel:'diesel'},100,a,b), /regular gasoline price/);
  assert.throws(() => compareTrip({...price,fuel:'furnace'},100,a,b), /road fuel/);
});
test('public keys and published combined ratings only', () => {
  assert.deepEqual(readPair('#cars=2025.82a3d3f5ee6e9cb8,2025.342f0a171150910c'),[
    {year:2025,id:'82a3d3f5ee6e9cb8'}, {year:2025,id:'342f0a171150910c'}]);
  assert.throws(() => readPair('#cars=../invalid,2025.342f0a171150910c'));
  assert.throws(() => readPair('#cars=2025.82a3d3f5ee6e9cb8,2025.82a3d3f5ee6e9cb8'));
  const v = {year:2040,make:'Sample',model:'Variant',kind:'fuel',fuel:'Z',combined:7.5,city:9,highway:6};
  assert.equal(ratedVehicle(v).consumption,7.5);
  assert.equal(ratedVehicle(v).fuel,'premium');
  assert.equal(ratedVehicle({...v,fuel:'D'}).fuel,'diesel');
  assert.throws(() => ratedVehicle({...v,kind:'plugin'}));
  assert.throws(() => ratedVehicle({...v,fuel:'E'}));
  assert.throws(() => ratedVehicle({...v,combined:null}));
});
