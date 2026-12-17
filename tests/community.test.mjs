import test from 'node:test';
import assert from 'node:assert/strict';
import {directoryIndex, oneTown, linkedCommunity} from '../web/community.mjs';

const row=(province,community)=>({province,community});
test('Require a single published community and province, never a fuzzy name or private fields',()=>{
  const index=directoryIndex([['BC','Langley'],['QC','Montréal'],['ON','Ottawa']]);
  assert.deepEqual(index.get(oneTown([row('QC','MONTREAL')])),{province:'QC',community:'Montréal'});
  assert.equal(index.get(oneTown([row('BC','LANGLEY'),row('BC','Langley')])).community,'Langley');
  for(const rows of [[],[row('ON','Langley')],[row('BC','Fort Langley')],[row('ON','Ottawa'),row('BC','Langley')],
      [row('BC','Langley'),row('BC','Fort Langley')],[row('ON','123 Some Street')],[{province:'BC',address:'Langley'}]]) {
    assert.equal(index.get(oneTown(rows)),undefined);
  }
});

test('A named community can be selected among wider matches without guessing across provinces',()=>{
  assert.equal(oneTown([row('BC','Langley'),row('BC','Fort Langley')],'Langley'),'BC|LANGLEY');
  assert.equal(oneTown([row('BC','Langley'),row('BC','Fort Langley')],'Lang'),'');
  assert.equal(oneTown([row('BC','Richmond'),row('ON','Richmond')],'Richmond'),'');
  assert.equal(directoryIndex([['AB','CALGARY'],['AB','Calgary']]).get('AB|CALGARY').community,'Calgary');
});


const schools=[row('BC','Fort Langley'),row('BC','Fort Langley'),row('BC','Langley'),
  row('QC','Montréal'),row('ON','North Bay'),row('ON','North BAY')];
const town=(q,province='BC')=>linkedCommunity(new URLSearchParams(q),schools,province);
test('linked communities select only a unique published spelling in the requested province',()=>{
  assert.equal(town('province=BC&community=FORT+LANGLEY'),'Fort Langley');
  assert.equal(town('province=bc&community=fort+Langley'),'Fort Langley');
  assert.equal(town('province=QC&community=MONTRÉAL','QC'),'Montréal');
  assert.equal(town('province=ON&community=North+Bay','ON'),'North Bay');
  assert.equal(town('province=ON&community=North+BAY','ON'),'North BAY');
  assert.equal(town('province=ON&community=NORTH+BAY','ON'),null);
  assert.equal(town('province=BC&community=Langley'),'Langley');
  assert.equal(town('community=Fort+Langley'),'Fort Langley');
  assert.equal(town('province=BC'),'');
});
test('never widen an invalid link or reinterpret text as a place',()=>{
  for(const url of ['province=BC&community=Fort+Lang','province=BC&community=fort-langley',
    'province=ON&community=Fort+Langley','province=BC&province=ON&community=Fort+Langley',
    'province=BC&community=Langley&community=Fort+Langley','community=FORT+LANGLEY',
    'province=BC&community=V1A+2B3','province=BC&community=123+Main+St']){
    assert.equal(town(url),null,url);
  }
  assert.equal(town('province=QC&community=Montreal','QC'),null);
  assert.equal(town('province=ON&community=FORT+LANGLEY','ON'),null);
  assert.equal(town('province=XX&community=Fort+Langley',''),null);
});
