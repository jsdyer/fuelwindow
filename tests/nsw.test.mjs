import test from 'node:test';
import assert from 'node:assert/strict';
import { amount, compare, fillCents, freshness, fuelName, indexEdition, matching, startingPair } from '../web/nsw/model.mjs';

const checkedAt = '2026-12-19T19:45:00Z';
const current = Date.parse(checkedAt);
const receipt = ['NSW_FUEL_API_KEY','NSW_FUEL_API_SECRET'].map(key =>
  ({key,checkedAt,lastSuccessAt:checkedAt,status:'ok'}));
const quote = (fuel,cents) => ({fuel,cents,updated:'2026-12-18 17:00:34'});
const stations = [
  {code:'1',name:'Central',address:'4 George St, PARRAMATTA NSW 2150',brand:'Test',prices:[quote('U91',189.9)]},
  {code:'2',name:'Rapid',address:'2150 Main Road, NORTH PARRAMATTA NSW 2151',brand:'Other',prices:[quote('U91',184.9)]},
  {code:'3',name:'East',address:'2 High St, NORTH PARRAMATTA NSW 2151',brand:'Test',prices:[quote('U91',184.9),quote('EXTRA',165)]},
];
const data = {checkedAt, stationCount:stations.length, priceCount:4, stations};
const index = indexEdition(data);
const unleaded = index.get('U91');

test('free text matches brand, address or name, and exact postcodes exclude street numbers', () => {
  const codes = q => matching(unleaded,q).map(s => s.code);
  assert.deepEqual(codes('2150'), ['1']);
  assert.deepEqual(codes('2151, 2150'), ['3','2','1']);
  assert.deepEqual(codes(' North  PARRA '), ['3','2']);
  assert.deepEqual(codes('TEST high'), ['3']);
  assert.deepEqual(codes('rapid'), ['2']);
  assert.deepEqual(codes('missing'), []);
  assert.deepEqual(codes('???'), []);
  assert.deepEqual(codes(''), ['3','2','1']);
});

test('unknown new grades, single matches, ties and empty searches work', () => {
  assert.equal(fuelName('EXTRA'), 'EXTRA');
  const single = startingPair(matching(index.get('EXTRA'),''));
  assert.equal(single[0].code,'3');
  assert.equal(single[1], undefined);
  assert.equal(compare(...single,50,8),null);
  assert.deepEqual(startingPair([]),[undefined,undefined]);
  const ties = startingPair(matching(unleaded,'2151'));
  assert.deepEqual(compare(...ties,50,8),{saving:0,cheaper:null,km:0});
  const pair = startingPair(matching(unleaded,''));
  assert.deepEqual(pair.map(s=>s.code),['3','1']);
});

test('each fill rounds once then savings use the cheaper pump price for extra fuel', () => {
  assert.equal(fillCents(189.9,50),9495);
  assert.equal(fillCents(180.1,5),901);
  assert.equal(fillCents(99.9,10.01),1000);
  const result = compare({cents:185},{cents:180},50,8);
  assert.equal(result.cheaper,'B');
  assert.equal(result.saving,250);
  assert.ok(Math.abs(result.km - 17.361111)<1e-6);
  assert.equal(compare({cents:180},{cents:185},50,null).km,null);
  assert.equal(compare({cents:180},{cents:185},null,8),null);
});

test('invalid user values cannot turn a missing figure into a zero price', () => {
  for(const input of ['0',-1,100001,NaN,'','1.234','Infinity'])
    assert.equal(amount(input,100000),null);
  assert.equal(amount('100000.00',100000),100000);
  assert.equal(amount('7.35',200),7.35);
});

test('broken input, duplicate prices and partial downloads are rejected', () => {
  assert.throws(()=>indexEdition({...data, priceCount:5}));
  assert.throws(()=>indexEdition({...data, stationCount:1}));
  assert.throws(()=>indexEdition({...data, stations:[stations[0],stations[0],stations[2]]}));
  for (const bad of [quote('U91',188),quote('DL',0),quote('DL',null)]) {
    const altered=structuredClone(data);
    altered.stations[0].prices.push(bad);
    assert.throws(()=>indexEdition({...altered,priceCount:5}));
  }
});

test('both receipts must match the saved edition and freshness is independently checked', () => {
  const hours = n => current+n*3600000;
  assert.equal(freshness(checkedAt,receipt,hours(42)),'');
  assert.match(freshness(checkedAt,receipt,hours(43)),/42 hours/);
  assert.match(freshness(checkedAt,receipt,hours(-1)),/clock/);
  assert.match(freshness(checkedAt,null,current),/unavailable/);
  assert.match(freshness(checkedAt,receipt.slice(0,1),current),/incomplete/);
  assert.match(freshness(checkedAt,[...receipt,receipt[0]],current),/incomplete/);
  for(const index of [0,1]) {
    const failed=structuredClone(receipt);
    failed[index].status='rejected';
    assert.match(freshness(checkedAt,failed,hours(44)),/last verified.*42 hours/);
    const mismatch=structuredClone(receipt);
    mismatch[index].lastSuccessAt=null;
    assert.match(freshness(checkedAt,mismatch,current),/does not match/);
  }
});
