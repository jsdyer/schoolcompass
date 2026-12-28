import test from 'node:test';import assert from 'node:assert/strict';import {filterRows,csvCell,exportCsv,safeLink,linkedBoard} from '../web/model.mjs';
const rows=[{id:'qc-trade-1234-5678-90',name:'Électricité Exemple',province:'QC',community:'Montréal',kind:'Entrepreneur',programs:['16'],aliases:'Autre Société',postal:'H1A1A1'},{id:'bc-1',name:'Example School',province:'BC',community:'Langley',kind:'Elementary',programs:['Early French immersion']}];
test('accent-insensitive multi-term search and nondefault data expansion',()=>{assert.equal(filterRows(rows,{query:'electricite montreal'}).length,1);assert.equal(filterRows(rows,{query:'autre societe'}).length,1);assert.equal(filterRows([...rows,{...rows[1],id:'new',community:'Kelowna'}],{query:'kelowna'}).length,1)});
test('licence search accepts spacing and punctuation without treating missing hits as status',()=>{assert.equal(filterRows(rows,{query:'1234567890'}).length,1);assert.equal(filterRows(rows,{query:'1234 5678 90'}).length,1);assert.equal(filterRows(rows,{query:'9999999999'}).length,0)});
test('type, province, published program and saved IDs combine',()=>{assert.equal(filterRows(rows,{province:'BC',tag:'Early French immersion',saved:new Set(['bc-1'])}).length,1);assert.equal(filterRows(rows,{province:'QC',kind:'Elementary'}).length,0)});
test('CSV prevents spreadsheet formulas and preserves quotes and source dates',()=>{assert.equal(csvCell('=cmd()'),'"\'=cmd()"');assert.equal(csvCell('a"b'),'"a""b"');assert.equal(csvCell('\n=1'),'"\'\n=1"');const csv=exportCsv([{...rows[0],source_id:'s',details:{Status:'Active'}}],[{id:'s',page:'https://example.org/source',edition:'2024/25',retrieved_at:'2026-11-29',licence:'Open'}]);assert.ok(csv.includes('2024/25'));assert.ok(csv.includes('https://example.org/source'));assert.ok(csv.includes('Status: Active'))});
test('untrusted URLs never become script or credential links',()=>{assert.equal(safeLink('javascript:alert(1)'),'');assert.equal(safeLink('https://person:password@example.org'),'');assert.equal(safeLink('https://example.org'),'https://example.org/')});

test('exact community links exclude similarly named places',()=>{const extra={...rows[1],id:'bc-2',community:'Fort Langley'};assert.equal(filterRows([...rows,extra],{province:'BC',community:'Langley'}).length,1);assert.equal(filterRows([...rows,extra],{query:'Langley'}).length,2)});

test('board, community, province, program, shortlist and query all constrain results',()=>{
 const first={...rows[1],operator:'Toronto DSB',province:'ON',community:'Toronto'};
 const second={...first,id:'on-2',operator:'Toronto CDSB'};
 const sample=[first,second,{...first,id:'on-3',community:'North York'},{...first,id:'on-4',operator:null}];
 assert.equal(filterRows(sample,{query:'Toronto DSB'}).length,3);
 assert.deepEqual(filterRows(sample,{board:'Toronto DSB',province:'ON',community:'Toronto',query:'Example',kind:'Elementary',tag:'Early French immersion',saved:new Set([first.id,second.id])}),[first]);
 assert.deepEqual(filterRows(sample,{board:'Toronto DSB',province:'NS'}),[]);
 assert.deepEqual(filterRows(sample,{board:'Toronto'}),[]);
 const board=(search,province='ON')=>linkedBoard(new URLSearchParams(search),sample,province);
 assert.equal(board('province=on&board=Toronto+DSB'),'Toronto DSB');
 assert.equal(board('board=Toronto+CDSB',''),'Toronto CDSB');
 assert.equal(board('province=ON'),'');
 for(const search of ['board=Toronto','board=Toronto+DSB&board=Toronto+CDSB','province=ON&province=BC&board=Toronto+DSB','province=XX&board=Toronto+DSB'])assert.equal(board(search),null);
 assert.equal(board('province=NS&board=Toronto+DSB','NS'),null);
 assert.equal(board('province=XX&board=Toronto+DSB',''),null);
});

test('postal codes match either published spacing convention',()=>{
 const school={...rows[0],id:'ns-school-1',postal:'B3H 0A4'};
 assert.deepEqual(filterRows([school],{query:'b3h0a4'}),[school]);
 assert.deepEqual(filterRows([{...school,postal:'B3H0A4'}],{query:'b3h 0a4'}).map(r=>r.id),[school.id]);
});
test('street address search finds the school even without its name',()=>{
 const school={...rows[1],address:'123 Test Avenue'};
 assert.deepEqual(filterRows([school],{query:'123 test avenue'}),[school]);
});
test('postal areas match the first three characters only and require a published code',()=>{
 const town={...rows[0],postal:'C1A 1C1'};
 const other={...rows[1],postal:'L0C 1A0'};
 const missing={...rows[1],postal:null,address:'C1A 1C1'};
 assert.deepEqual(filterRows([town,other,missing],{query:'c1a'}),[town]);
 assert.deepEqual(filterRows([town,other,missing],{query:'c1a-1c1'}),[town]);
 assert.deepEqual(filterRows([town,other,missing],{query:'c1a',province:'BC'}),[]);
});

test('permalinks resolve one full school ID without changing partial search',()=>{
 const campuses=[{id:'nl-schools-40'},{id:'nl-schools-4'},{id:'nl-schools-406'}];
 const query='nl-schools-4';
 assert.deepEqual(filterRows(campuses,{query,exact:'1'}),[campuses[1]]);
 assert.equal(filterRows(campuses,{query}).length,3);
 assert.equal(filterRows(campuses.slice(2),{query,exact:'1'}).length,0);
});
