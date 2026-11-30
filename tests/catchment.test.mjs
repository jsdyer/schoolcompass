import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {relation, lookup, parsePoint, civicMatches} from '../web/catchments/geometry.mjs';
const rect = (w,s,e,n) => [[w,s],[e,s],[e,n],[w,n],[w,s]];
const withHole = [[rect(0,0,4,4),rect(1,1,2,2)],[rect(8,8,9,9)]];
test('shells, holes, vertices and disjoint components', () => {
  for (const [point, status] of [[[0.5,0.5],'inside'],[[1.5,1.5],'outside'],[[1.5,2],'boundary'],[[0,0],'boundary'],[[8.5,8.5],'inside'],[[6,6],'outside']])
    assert.equal(relation(point,withHole),status);
});
test('both adjacent schools survive a shared edge and overlap', () => {
  const layers = [{district:'Example',level:'Elementary',features:[
    {name:'West',polygons:[[rect(0,0,2,2)]]}, {name:'East',polygons:[[rect(2,0,4,2)]]},
    {name:'Middle',polygons:[[rect(1,0,3,2)]]}]}];
  assert.deepEqual(lookup(layers,[2,1]).map(m => [m.name,m.status]),[['West','boundary'],['East','boundary'],['Middle','inside']]);
});
test('only civic address candidates and geographic coordinates are accepted', () => {
  const hit = {properties:{civicNumber:1,matchPrecision:'CIVIC_NUMBER',localityName:'Surrey'},geometry:{type:'Point',coordinates:[-122.95,49.15]}};
  assert.deepEqual(civicMatches([hit,{...hit,properties:{...hit.properties,matchPrecision:'STREET'}},{...hit,properties:{...hit.properties,localityName:'Toronto'}}]),[hit]);
  assert.deepEqual(parsePoint(' 49.1, -122.95 '),[-122.95,49.1]);assert.equal(parsePoint('49, -190'),null);
  assert.equal(parsePoint('x,1'),null);assert.equal(parsePoint('12,13,14'),null);
});
test('two real public locations match both levels in their own district', () => {
  const data = JSON.parse(readFileSync(new URL('../web/data/catchments.json',import.meta.url)));
  for (const x of Object.values(data.examples)) {
    const levels = lookup(data.layers,x.point).filter(m => m.district === x.district).map(m => m.level);
    assert.ok(levels.includes('Elementary') && levels.includes('Secondary'));
  }
  assert.deepEqual(lookup(data.layers,[-63.57,44.65]),[]);
});
