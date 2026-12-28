export const fold = value => String(value ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase();
// An FSA is the start of a postal code. Searching all text can mistake
// the middle of another code, such as L0C 1A0, for C1A.
export function postalQuery(query) {
  const code = query.toUpperCase().replace(/[\s-]+/g,'');
  return /^[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ](?:\d[ABCEGHJKLMNPRSTVWXYZ]\d)?$/.test(code) ? code : '';
}
// Incoming board links must identify a published operator in the selected
// province. Never fall back to searching a school name or a city for the words.
export function linkedBoard(params, rows, province) {
  const names=params.getAll('board'), codes=params.getAll('province');
  if(!names.length)return '';
  if(names.length!==1 || codes.length>1)return null;
  if(!names[0])return '';
  if(codes.length && (!province || codes[0].toUpperCase()!==province))return null;
  return rows.some(r=>(!province || r.province===province) && r.operator===names[0]) ? names[0] : null;
}
export function schoolText(r){return fold([r.name,r.community,r.postal,r.id,r.aliases,r.operator,r.address,...(r.programs||[])].join(' '))}
export function filterRows(rows, {query='',exact='',community='',board='',province='',kind='',tag='',saved=null}={}) {
  const terms=fold(query).trim().split(/\s+/).filter(Boolean);
  const postal=postalQuery(query);
  const numeric=/^[\d\s-]+$/.test(query) ? query.replace(/\D/g,'') : '';
  return rows.filter(r=>(!exact||r.id===query)&&(!board||r.operator===board)&&(!community||fold(r.community)===fold(community))&&(!province||r.province===province)&&(!kind||r.kind===kind)&&(!tag||(r.programs||[]).includes(tag))&&(!saved||saved.has(r.id))&&(!terms.length||(postal ? postalQuery(String(r.postal||'')).startsWith(postal) : numeric ? r.id.replace(/\D/g,'').includes(numeric) : terms.every(t=>(r.searchText??schoolText(r)).includes(t)))));
}
export function csvCell(value) {
  let s=String(value??'');if (/^[\s]*[=+@-]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;
  return '"'+s.replaceAll('"','""')+'"';
}
export function exportCsv(rows,sources) {
  const headers=['Name','Province','Community','Type','Address','Postal code','Operator / board','Telephone','Programs / categories','Record ID','Details','Official lookup','Source','Source edition','Retrieved at','Licence'];
  return '\uFEFF'+[headers,...rows.map(r=>{const s=sources.find(s=>s.id===r.source_id)||{};return [r.name,r.province,r.community,r.kind,r.address,r.postal,r.operator,r.phone,(r.programs||[]).join('; '),r.id,Object.entries(r.details||{}).map(([k,v])=>k+': '+v).join('; '),r.record_url,s.page,s.edition,s.retrieved_at,s.licence]})].map(row=>row.map(csvCell).join(',')).join('\r\n');
}
export function safeLink(url) { try {const u=new URL(url);return ['https:','http:'].includes(u.protocol)&&!u.username?u.href:'';} catch{return ''} }
