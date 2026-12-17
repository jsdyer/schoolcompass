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


test('Care Compass groups apostrophe variants but links use an original published name',()=>{
  const straight="Fort Qu'Appelle", curly='Fort Qu’Appelle', letter='Fort QuʼAppelle';
  const key=oneTown([row('SK',straight)]);
  for(const names of [[straight,curly],[curly,straight],[letter,curly]]) {
    const index=directoryIndex([...names.map(city=>['SK',city]),['SK',"Qu'Appelle"]]);
    assert.deepEqual(index.get(key),{province:'SK',community:names[0]});
    assert.equal(index.get(oneTown([row('SK',"Qu'Appelle")])).community,"Qu'Appelle");
    assert.equal(index.get(oneTown([row('SK','Fort QuAppelle')])),undefined);
  }
  // A different published spelling still blocks a colliding key.
  assert.equal(directoryIndex([['SK',straight],['SK','Fort  Qu’Appelle'],['SK',curly]]).get(key),null);
  assert.equal(linkedCommunity(new URLSearchParams({province:'SK',community:curly}),[row('SK',straight)],'SK'),null);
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
