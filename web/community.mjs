// Incoming links select only an actual option from the published directory.
// Do not use the wider search fold here. Punctuation and accents distinguish towns.
export function linkedCommunity(params,rows,province) {
  const names=params.getAll('community'), codes=params.getAll('province');
  if(!names.length)return '';
  if(names.length!==1 || codes.length>1)return null;
  const [requested]=names;
  if(!requested)return '';
  if(codes.length && (!/^[a-z]{2}$/i.test(codes[0]) || codes[0].toUpperCase()!==province))return null;
  const towns=new Set(rows.filter(r=>!province || r.province===province).map(r=>r.community).filter(Boolean));
  if(towns.has(requested))return requested;
  // Never infer a province for a case variant. Repeated school rows are fine,
  // but two distinct published spellings would make the selection ambiguous.
  if(!codes.length || !province)return null;
  const key=s=>s.normalize('NFC').toLowerCase();
  const match=[...towns].filter(town=>key(town)===key(requested));
  return match.length===1 ? match[0] : null;
}

// Derive the destination from published places only. Never forward search text.
function townKey(code,city) {
  if(!/^[A-Z]{2}$/.test(code) || typeof city!=='string' || !/^[\p{L}\p{M} .’'ʼ,-]{2,100}$/u.test(city)) return '';
  const name=city.trim().normalize('NFD').replace(/\p{M}/gu,'').toUpperCase()
    .replace(/[’ʼ]/g,"'").replace(/\s+/g,' ').replace(new RegExp(', ?'+code+'\\.?$'),'').replace(/,$/,'');
  return name && !name.includes(',') ? code+'|'+name : '';
}
export function directoryIndex(pairs) {
  const index=new Map();
  for(const [code,city] of pairs) {
    const key=townKey(code,city);
    if(!key || city.includes(',')) continue;
    const place={province:code,community:city};
    if(!index.has(key)) index.set(key,place);
    else {
      const previous=index.get(key);
      if(!previous) continue;
      // Care Compass groups apostrophe variants under one locality key.
      // Keep a published spelling in the URL. Incoming school links stay strict.
      const fold=s=>s.normalize('NFD').replace(/\p{M}/gu,'').toUpperCase().replace(/[’ʼ]/g,"'");
      if(fold(previous.community)!==fold(city)) index.set(key,null);
      else if(previous.community===previous.community.toUpperCase() && /[a-z]/.test(city)) index.set(key,place);
    }
  }
  return index;
}
export function oneTown(rows,query='') {
  if(!rows.length) return '';
  const key=townKey(rows[0].province,rows[0].community);
  if(key && rows.every(r=>townKey(r.province,r.community)===key)) return key;
  // An exact community search can also return nearby places sharing a board
  // or provider name. Keep only a unique published town with that exact name.
  if(!query.trim()) return '';
  const places=new Set();
  for(const r of rows) {
    const place=townKey(r.province,r.community);
    if(place && place===townKey(r.province,query)) places.add(place);
  }
  return places.size===1 ? [...places][0] : '';
}
let towns;
export function showTownLink(box,rows,query) {
  const key=oneTown(rows,query);
  box.hidden=true;
  box.replaceChildren();
  box.dataset.place=key;
  if(!key) return;
  towns ??= fetch('/carecompass/data/communities.json',{credentials:'omit',referrerPolicy:'no-referrer'})
    .then(r=>r.ok?r.json():[]).then(directoryIndex).catch(()=>new Map());
  towns.then(index=>{
    const target=index.get(key);
    if(!target || box.dataset.place!==key) return;
    const city=target.community===target.community.toUpperCase()
      ? target.community.toLowerCase().replace(/(^|[ -])\p{L}/gu,s=>s.toUpperCase()) : target.community;
    const a=document.createElement('a');
    a.href='https://coolcode.ca/carecompass/?'+new URLSearchParams(target);
    a.referrerPolicy='no-referrer';
    a.textContent='Find child care in '+city+', '+target.province+' →';
    box.replaceChildren(a);
    box.hidden=false;
  });
}
