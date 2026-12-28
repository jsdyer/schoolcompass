import {showTownLink,linkedCommunity} from './community.mjs';
import {schoolText,postalQuery,filterRows,exportCsv,safeLink,linkedBoard} from './model.mjs?v=answers2';
const $=s=>document.querySelector(s),config=JSON.parse($('#app-config').textContent),base=new URL('./',import.meta.url);
const state={exact:'',rows:[],sources:[],shown:config.page_size,request:0,saved:new Set(),onlySaved:false,invalidBoard:false};
const key='coolcode:'+config.id+':shortlist';
try{const saved=JSON.parse(localStorage.getItem(key)||'[]');if(Array.isArray(saved))state.saved=new Set(saved.filter(x=>typeof x==='string').slice(0,config.max_shortlist))}catch{}
const chunks=new Map();
async function getJSON(path){const r=await fetch(new URL(path,base));if(!r.ok)throw Error('Data request failed ('+r.status+').');return r.json()}
async function detail(row){if(!chunks.has(row.chunk))chunks.set(row.chunk,getJSON('data/chunks/'+row.chunk+'.json').then(rs=>new Map(rs.map(r=>[r.id,r]))).catch(e=>{chunks.delete(row.chunk);throw e}));const r=(await chunks.get(row.chunk)).get(row.id);if(!r)throw Error('The data changed while this page was open. Reload to use the latest capture.');return r}
function node(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el}
function link(text,url){const a=node('a',text);a.href=safeLink(url)||'#';a.rel='noopener noreferrer';return a}
function values(field,rows=state.rows){return [...new Set(rows.flatMap(r=>Array.isArray(r[field])?r[field]:[r[field]]).filter(Boolean))].sort((a,b)=>a.localeCompare(b))}
function options(selector,items,label){const select=$(selector);select.replaceChildren(new Option(label,''),...items.map(x=>new Option(selector==='#tag'&&config.tag_labels?.[x]?x+' · '+config.tag_labels[x]:selector==='#province'&&config.province_names?.[x]?config.province_names[x]+' ('+x+')':x,x)))}
function updateFacets(){
 const province=$('#province').value;
 const rows=province?state.rows.filter(row=>row.province===province):state.rows;
 for(const [control,field,label] of [['#community','community','All communities'],['#board','operator','All boards and operators'],['#kind','kind','All types'],['#tag','programs','All programs']]){
  const previous=$(control).value,available=values(field,rows);
  options(control,available,label);
  if(available.includes(previous))$(control).value=previous;
 }
}
function source(r){return state.sources.find(s=>s.id===r.source_id)}
function card(r){
 const s=source(r),article=node('article',undefined,'record');article.append(node('p',r.province+' · '+r.community,'eyebrow'),node('h3',r.name),node('p',r.kind,'type'));
 const lead=node('dl',undefined,'lead-facts');
 const more=node('details');
 const facts=node('dl');
 for(const [k,v] of Object.entries(r.details)){
  const list=/^(Grades|Exact grades|Teaching levels|School levels|Programs|French programs|Language)/.test(k)?lead:facts;
  list.append(node('dt',k),node('dd',v));
 }
 if(lead.childElementCount)article.append(lead);
 if(r.address)article.append(node('p',r.address+(r.postal?' · '+r.postal:''),'address'));
 if(r.phone)article.append(node('p','Telephone: '+r.phone));
 more.append(node('summary','School details'));
 if(r.aliases)more.append(node('p','Also listed as '+r.aliases));
 if(r.operator)more.append(node('p','Board or operator · '+r.operator));
 more.append(facts);
 const links=node('div',undefined,'links');links.append(link(r.source_id.endsWith('-odef')?'Current territorial directory':r.source_id==='sk-schools'?'Provincial registry (CSV)':'Official lookup',r.record_url||s.page));if(r.latitude!==null&&r.longitude!==null)links.append(link('View published location on OpenStreetMap','https://www.openstreetmap.org/?mlat='+r.latitude+'&mlon='+r.longitude+'#map=16/'+r.latitude+'/'+r.longitude));article.append(links);
 article.append(node('p',s.edition+' · Retrieved '+s.retrieved_at.slice(0,10),'source-date'));
 if(s.retained)article.append(node('p','The latest source check failed on '+s.retained.attempted_at.slice(0,10)+' UTC. Confirm details with the school.','warning'));
 if(r.province==='BC'&&config.id==='carehomeatlas')article.append(node('p','Historical 2022 directory — verify current registration.','warning'));
 const foot=node('div',undefined,'links');foot.append(link('Source & licence',s.page));const save=node('button',state.saved.has(r.id)?'Remove from shortlist':'Add to shortlist');save.type='button';save.setAttribute('aria-pressed',String(state.saved.has(r.id)));save.onclick=()=>{if(state.saved.has(r.id))state.saved.delete(r.id);else if(state.saved.size<config.max_shortlist)state.saved.add(r.id);else{$('#message').textContent='Compare up to '+config.max_shortlist+' records. Remove one to add another.';return}try{localStorage.setItem(key,JSON.stringify([...state.saved]))}catch{$('#message').textContent='Browser storage is unavailable. Your shortlist will last for this tab.'}render()};save.dataset.school=r.id;save.setAttribute('aria-description',r.name);const direct=node('a','Link to school');
 direct.href='?'+new URLSearchParams({province:r.province,query:r.id,exact:'1'})+'#results';
 foot.prepend(direct);
 article.append(save,more,foot);
 return article;
}
function controls(){return {exact:state.exact,query:$('#query').value,community:$('#community').value,province:$('#province').value,board:$('#board').value,kind:$('#kind').value,tag:$('#tag').value,saved:state.onlySaved?state.saved:null}}
function filtered(){return filterRows(state.rows,controls())}
function showBoard(rows){
 const board=$('#board').value, name=$('#board-name'), guide=$('#powerschool-link');
 name.textContent=board?'Board or operator · '+board:'';
 name.hidden=!board;
 guide.hidden=true;
 guide.replaceChildren();
 if(!board||!rows.length||state.onlySaved)return;
 const match=config.powerschool_guides.find(g=>g.operator===board&&rows.every(r=>r.province===g.province));
 if(!match)return;
 const a=link('PowerSchool notice for this board →','https://coolcode.ca/breachledger/cases/powerschool/?'+new URLSearchParams({board:match.guide}));
 a.referrerPolicy='no-referrer';
 guide.append(a,' A school listing alone cannot tell you whose records were affected.');
 guide.hidden=false;
}
async function render(unmatchedTown=false){
 const invalid=unmatchedTown||state.invalidBoard;
 const id=++state.request,rows=invalid?[]:filtered();
 $('#share').disabled=$('#export').disabled=invalid;
 $('#town-warning').hidden=!unmatchedTown;
 $('#board-warning').hidden=!state.invalidBoard;
 showBoard(rows);
 showTownLink($('#care-link'),state.onlySaved ? [] : rows,$('#query').value);
 const province=$('#province').value;
 const note=$('#coverage-note');
 const sk=state.sources.find(s=>s.id==='sk-schools');
 note.textContent=({
   MB:'The index includes adult learning centres. Each result shows when its grades, programs and address were checked.',
   SK:sk ? sk.edition+'. Community means mailing location. The registry includes summer and adult programs.' : '',
   YT:'Historical 2024 school directory. Use the official Yukon listing to confirm current details.',
   NT:'Historical 2023/24 school directory. Use the official NWT listing to confirm current details.',
   NU:'Historical 2024 school directory. Use the official Nunavut listing to confirm current details.',
   NL:'Search NLSchools and the French-language board together. Saint-Jean appears under St. John’s in the community list.'
 })[province]||'';
 note.hidden=!note.textContent;
 const focused=document.activeElement?.dataset?.school;
 $('#jump').disabled=false;
 $('#jump').textContent='Find';
 const applied=['province','community','board','kind','tag'].map(k=>$('#'+k).value).filter(Boolean);
 $('#applied').textContent=applied.length?' · '+applied.join(' · '):' & places';
 if(invalid)$('#refine').open=true;
 $('#result-count').textContent=rows.length.toLocaleString()+' matching '+(rows.length===1?'school':config.noun);$('#shortlist').textContent='Shortlist ('+state.saved.size+')';$('#shortlist').setAttribute('aria-pressed',String(state.onlySaved));$('#more').hidden=rows.length<=state.shown;$('#compare').disabled=state.saved.size===0;if(!$('#comparison').hidden)$('#comparison').hidden=true;
 const params=new URLSearchParams();for(const [k,v] of Object.entries(controls()))if(v&&k!=='saved')params.set(k,v);if(state.onlySaved)params.set('shortlist','1');history.replaceState(null,'',location.pathname+(params.size?'?'+params:'')+location.hash);
 $('#results').setAttribute('aria-busy','true');
 try {const records=await Promise.all(rows.slice(0,state.shown).map(detail));if(id!==state.request)return;$('#results').replaceChildren(...records.map(card));if(focused){
   const next=[...document.querySelectorAll('[data-school]')].find(b=>b.dataset.school===focused);
   (next||$('#result-count')).focus({preventScroll:Boolean(next)});
  }
  if(!rows.length){
   const empty=node('div',undefined,'empty');
   empty.append(node('p',state.invalidBoard?'Choose a board above to see matching schools.':unmatchedTown?'Choose a community above to see matching schools.':'No matches in these records. Try a shorter name or change the filters.'));
   const postal=postalQuery($('#query').value);
   if(postal && !invalid){
    const missing=values('province').filter(code=>(!province||province===code)&&!state.rows.some(r=>r.province===code&&postalQuery(String(r.postal||'')).length>=postal.length));
    if(missing.length)empty.append(node('p','No usable postal codes for '+new Intl.ListFormat('en-CA').format(missing.map(code=>config.province_names[code]||code))+'. Try searching by community.'));
    if(postal.length===6){
     const prefix=postal.slice(0,3);
     const count=filterRows(state.rows,{...controls(),query:prefix}).length;
     if(count){
      const area=node('button','Search postal area '+prefix+' · '+count.toLocaleString());
      area.onclick=()=>{$('#query').value=prefix;state.shown=config.page_size;render();$('#result-count').focus()};
      empty.append(area);
     }
    }
   }
   if($('#query').value.trim() && (state.exact||state.onlySaved || ['#province','#community','#board','#kind','#tag'].some(k=>$(k).value))){
    const wider=node('button','Search all covered provinces and territories with this text');
    wider.onclick=()=>{reset(true);$('#result-count').focus()};
    empty.append(wider);
   }
   $('#results').append(empty);
  }}
 catch(e){if(id===state.request)$('#results').replaceChildren(node('p',e.message+' Reload to retry.','warning'))}finally{if(id===state.request)$('#results').setAttribute('aria-busy','false')}
}
function clearBoard(){state.invalidBoard=false;$('#board').value=''}
function reset(keepQuery=false){state.exact='';state.onlySaved=false;clearBoard();if(!keepQuery)$('#query').value='';$('#community').value='';$('#province').value='';updateFacets();$('#kind').value='';$('#tag').value='';state.shown=config.page_size;render()}
async function download(rows){$('#message').textContent='Preparing '+rows.length+' records…';try{const full=[];for(let i=0;i<rows.length;i+=50)full.push(...await Promise.all(rows.slice(i,i+50).map(detail)));const url=URL.createObjectURL(new Blob([exportCsv(full,state.sources)],{type:'text/csv;charset=utf-8'}));const a=node('a');a.href=url;a.download=config.id+'-'+new Date().toISOString().slice(0,10)+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);$('#message').textContent='CSV includes source editions, retrieval dates and source links.'}catch(e){$('#message').textContent=e.message}}
async function start(){
 try{
  // The static form is usable before the module and index arrive. Preserve
  // text already in the field, including a deliberate clear during loading.
  const queryInput=$('#query');
  let edited=false;
  const onEarlyInput=()=>{edited=true};
  queryInput.addEventListener('input',onEarlyInput);
  const data=await getJSON('data/search.json').finally(()=>queryInput.removeEventListener('input',onEarlyInput));
  const earlySearch=edited || queryInput.value!=='';
  state.rows=data.records;
  for(const row of state.rows)row.searchText=schoolText(row);
  state.sources=data.sources;state.saved=new Set([...state.saved].filter(id=>state.rows.some(r=>r.id===id)));
  options('#province',values('province'),'All covered provinces and territories');
  const params=new URLSearchParams(location.search);
  // The introductory example must not silently restrict the first typed
  // search or a shared search with no province parameter to British Columbia.
  let example=!earlySearch&&!['query','community','province','board','kind','tag'].some(k=>params.has(k));
  const code=params.get('province')??(example?config.default_province:'');
  $('#province').value=(params.has('community')||params.has('board')) && /^[a-z]{2}$/i.test(code) ? code.toUpperCase() : code;
  updateFacets();
  const town=linkedCommunity(params,state.rows,$('#province').value);
  $('#community').value=town??'';
  const board=linkedBoard(params,state.rows,$('#province').value);
  state.invalidBoard=board===null;
  $('#board').value=board??'';
  let presetQuery=example;
  if(!earlySearch)queryInput.value=params.get('query')??(presetQuery?config.default_query:'');
  // Earlier school links used the full ID and #results without the exact flag.
  if(!earlySearch && queryInput.value && (params.get('exact')==='1' ||
    (location.hash==='#results' && state.rows.some(row=>row.id===queryInput.value))))state.exact='1';
  queryInput.addEventListener('focus',()=>{if(presetQuery||state.exact)queryInput.select()});
  $('#kind').value=params.get('kind')||'';$('#tag').value=params.get('tag')||'';
  for(const selector of ['#query','#province','#kind','#tag','#community','#board'])$(selector).addEventListener(selector==='#query'?'input':'change',()=>{
   if(selector==='#query')state.exact='';
   if(example && selector==='#query'){$('#province').value='';updateFacets()}
   example=false;
   if(selector==='#province')updateFacets();
   if(selector==='#province'||selector==='#board'){
    state.invalidBoard=false;
    if(presetQuery)$('#query').value='';
   }
   if(selector==='#query'||selector==='#province'||selector==='#board')presetQuery=false;
   state.shown=config.page_size;render();
  });
  for(const [label,query,province,community] of config.presets){
   const b=node('button',label);b.type='button';b.onclick=()=>{
    example=false;state.exact='';state.onlySaved=false;presetQuery=true;$('#query').value=query;$('#province').value=province;
    clearBoard();updateFacets();$('#community').value=community||'';$('#kind').value='';$('#tag').value='';
    state.shown=config.page_size;render();
   };$('#presets').append(b);
  }
  const jump=()=>{$('#result-count').focus();$('#result-count').scrollIntoView({block:'start'})};
  $('#jump').onclick=jump;
  $('#query').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();jump()}};
  $('#reset').onclick=()=>reset();$('#more').onclick=()=>{state.shown+=config.page_size;render()};$('#shortlist').onclick=()=>{state.onlySaved=!state.onlySaved;if(state.onlySaved){state.exact='';clearBoard();$('#query').value='';$('#community').value='';$('#province').value='';updateFacets();$('#kind').value='';$('#tag').value=''}render()};
  $('#export').onclick=()=>download(filtered());$('#compare').onclick=async()=>{const selected=state.rows.filter(r=>state.saved.has(r.id));try{const rows=await Promise.all(selected.map(detail));const container=$('#comparison');container.replaceChildren(node('h2','Compare your shortlist'));const table=node('table'),head=node('tr');head.append(node('th','Published field'));rows.forEach(r=>head.append(node('th',r.name)));table.append(head);for(const k of ['Province','Community','Type','Address','Operator / board',...new Set(rows.flatMap(r=>Object.keys(r.details))),'Source edition','Retrieved']){const tr=node('tr');tr.append(node('th',k));for(const r of rows){const s=source(r);const v={'Province':r.province,'Community':r.community,'Type':r.kind,'Address':r.address,'Operator / board':r.operator,'Source edition':s.edition,'Retrieved':s.retrieved_at.slice(0,10)}[k]??r.details[k]??'Not supplied';tr.append(node('td',v||'Not supplied'))}table.append(tr)}container.append(table);container.hidden=false;container.focus();container.scrollIntoView({block:'start'})}catch(e){$('#message').textContent=e.message}};
  $('#share').onclick=async()=>{const u=new URL(location.href);u.searchParams.delete('shortlist');try{await navigator.clipboard.writeText(u.href);$('#message').textContent='Search link copied. Saved shortlist stays on this device.'}catch{$('#message').textContent=u.href}};
  $('#print').onclick=()=>window.print();$('#loading').hidden=true;await render(town===null);
  if(!edited && document.activeElement===document.body && ['#results','#result-count'].includes(location.hash)){
   $(location.hash).scrollIntoView({block:'start'});
  }
 }catch(e){$('#loading').textContent='Search could not load. '+e.message+' The community guides and source downloads below remain available.'}
}
start();
