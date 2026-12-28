"""Offline directory build: small search index, lazy details and evidence-backed place pages."""
import json,re,shutil,hashlib,csv,io,unicodedata
from pathlib import Path
from html import escape as h
from urllib.parse import urlencode
from collections import Counter
import base_build
from build_catchments import write_pages
from search_metadata import add_search_metadata
ROOT=Path(__file__).resolve().parents[1]
def slug(s):return re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()).strip('-')
def js(value):return json.dumps(value,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
def date(s):return s.get('resource_modified') or s.get('http_last_modified') or 'Not published as one dataset date'
def retention_notice(s):
 if 'retained' not in s:return ''
 return ('<p class="notice"><strong>'+h(s['title'])+' unavailable on '+h(s['retained']['attempted_at'][:10])+
         ' UTC.</strong> Showing the complete file retrieved '+h(s['retrieved_at'][:10])+
         '. Confirm current details with the school.</p>')
def sources_html(sources):
 return ''.join('<article class="source"><h3>'+h(s['title'])+'</h3>'+retention_notice(s)+'<p>'+h(s['edition'])+'</p><p>'+h(s['note'])+'</p><p>Retrieved '+h(s['retrieved_at'])+(' · Independent download matched the complete reviewed workbook.' if s.get('independent_checked_at') else '')+' · Publisher resource date: '+h(date(s))+'</p><p>'+h(s['licence'])+' · '+str(s['records'])+' records</p><a href="'+h(s['page'],quote=True)+'">Publisher or terms</a> · <a href="'+h(s['download_url'],quote=True)+'">Original source</a></article>' for s in sources)
def record_html(r,s,prefix=''):
 def fact(k,v):return '<dt>'+h(k)+'</dt><dd>'+h(v)+'</dd>'
 main,other=[],[]
 for k,v in r['details'].items():
  target=main if k.startswith(('Grades','Exact grades','Teaching levels','School levels','Programs','French programs','Language')) else other
  target.append(fact(k,v))
 lead='<dl class="lead-facts">'+''.join(main)+'</dl>' if main else ''
 operator='<p>Board or operator · '+h(r['operator'])+'</p>' if r['operator'] else ''
 direct=h(prefix+'?'+urlencode({'province':r['province'],'query':r['id'],'exact':'1'})+'#results')
 official='Provincial registry (CSV)' if r['source_id']=='sk-schools' else 'Official lookup'
 return (f'<article class="record"><p class="eyebrow">{h(r["province"]+" · "+r["community"])}</p>'
         f'<h3>{h(r["name"])}</h3><p class="type">{h(r["kind"])}</p>{lead}<p>{h(r["address"])}</p>'
         f'<p class="source-date">{h(s["edition"])} · Retrieved {h(s["retrieved_at"][:10])}</p>'
         f'<a href="{h(r["record_url"] or s["page"],quote=True)}">{official}</a>'
         f' · <a href="{direct}">Link to school</a>'
         f'<details><summary>School details</summary>{operator}<dl>{"".join(other)}</dl></details></article>')
def write_csv(path,rows,sources):
 out=io.StringIO();w=csv.writer(out);w.writerow(['name','province','community','type','address','operator','id','source_url','source_edition','retrieved_at','details','official_lookup','postal','telephone','programs','terms'])
 for r in rows:
  s=sources[r['source_id']];vals=[r['name'],r['province'],r['community'],r['kind'],r['address'],r['operator'],r['id'],s['page'],s['edition'],s['retrieved_at'],json.dumps(r['details'],ensure_ascii=False),r.get('record_url') or s['page'],r.get('postal'),r.get('phone'),', '.join(r.get('programs',[])),s['licence']]
  w.writerow(["'"+v if re.match(r'^\s*[=+@-]',v) else v for v in vals])
 path.write_text('\ufeff'+out.getvalue())
def build(root=ROOT):
 tool=base_build.metadata(root);config=json.loads((root/'config.json').read_text());capture=json.loads((root/'web/data/latest.json').read_text());records=sorted(capture['records'],key=lambda r:(r['name'].casefold(),r['id']));sources=capture['sources'];source_map={s['id']:s for s in sources}
 if not records or len({r['id'] for r in records})!=len(records):raise ValueError('Missing or duplicate snapshot records')
 base_build.build(root);out=root/'dist'
 (out/'data/mb-profiles.json').unlink(missing_ok=True)
 # Only public community names. Keep the cross-directory lookup small.
 towns=sorted({(r['province'],r['community']) for r in records if r.get('community')})
 (out/'data/communities.json').write_text(js(towns),encoding='utf-8')
 chunks=out/'data/chunks';chunks.mkdir();index=[]
 for i in range(0,len(records),config['chunk_size']):
  group=records[i:i+config['chunk_size']];payload=js(group);name=hashlib.sha256(payload.encode()).hexdigest()[:20];(chunks/(name+'.json')).write_text(payload)
  for r in group:index.append({k:r[k] for k in ['id','name','province','community','kind','programs','postal','aliases','operator','address']}|{'chunk':name})
 (out/'data/search.json').write_text(js({'sources':sources,'records':index}));(out/'data/config.json').write_text(js(config))
 # Exports and static results use the same capture as the browser search.
 write_csv(out/'data/records.csv',records,source_map)
 provinces=Counter(r['province'] for r in records);summary='<div class="summary"><div class="stat"><strong>'+f'{len(records):,}'+'</strong>'+h(config['noun'])+'</div>'+''.join('<div class="stat"><strong>'+f'{v:,}'+'</strong>'+h(k)+'</div>' for k,v in sorted(provinces.items()))+'</div><p>Oldest successful directory retrieval on '+h(capture['checked_at'][:10])+'. Source editions are shown separately below.</p>'
 summary+=''.join(retention_notice(s) for s in sources)
 related='<nav aria-label="Related tools">'+''.join('<a href="'+h(x['url'])+'">'+h(x['title'])+'</a>' for x in config['related'])+'<a href="https://coolcode.ca/field-notes/schools-care-homes-and-trade-licences/">How to read these directories</a></nav>'
 links=''.join('<li><a href="'+h(x['url'])+'">'+h(x['title'])+'</a></li>' for x in config['official_links'])
 main=(out/'index.html').read_text();main=main.replace('<!-- summary -->',summary).replace('<!-- caution -->',h(config['caution'])).replace('<!-- sources -->',sources_html(sources)).replace('<!-- official-links -->',links).replace('<!-- related -->',related).replace('<!-- questions -->',''.join('<li>'+h(q)+'</li>' for q in config['questions'])).replace('<!-- app-config -->','<script id="app-config" type="application/json">'+js(config|{'id':tool['id']})+'</script>')
 # Configured community examples plus one directory per covered province.
 places=config.get('guide_places',[[preset[2],preset[3] if len(preset)>3 else preset[1]] for preset in config['presets']]);guides=[]
 for p in sorted(provinces):guides.append((p.lower(),config.get('province_names',{}).get(p,p),[r for r in records if r['province']==p],{'province':p,'query':''}))
 seen=set()
 for p,q in places:
  name=slug(p+'-'+q)
  if name in seen:continue
  seen.add(name);rows=[r for r in records if r['province']==p and slug(r['community'])==slug(q)]
  if rows:guides.append((name,q+', '+p,rows,{'province':p,'community':rows[0]['community'],'query':''}))
 catchment_urls,school_maps=write_pages(root,out,tool,capture,config.get("catchment_guides",[]),slug)
 urls=['https://coolcode.ca'+tool['url']];directory=[]
 for name,label,rows,params in guides:
  route=tool['url']+'communities/'+name+'/';directory.append((name,label,len(rows)));folder=out/'communities'/name;folder.mkdir(parents=True)
  title=config['noun'].capitalize()+' in '+label;url='https://coolcode.ca'+route
  counts=Counter(r['kind'] for r in rows);used=[s for s in sources if any(r['source_id']==s['id'] for r in rows)]
  body='<h1>'+h(title)+'</h1>'+''.join(retention_notice(s) for s in used)+'<p>'+h(str(len(rows))+' '+config['noun']+' in the saved directory.')+'</p><details><summary>School types and coverage</summary><p class="notice">'+h(config['caution'])+'</p><ul>'+''.join('<li>'+h(k)+': '+str(v)+'</li>' for k,v in sorted(counts.items()))+'</ul></details><div class="actions"><a class="button primary" href="../../?'+h(urlencode(params))+'#search">Search these records</a><a class="button" href="records.csv">Download all '+str(len(rows))+' records as CSV</a></div><p>Showing '+str(min(40,len(rows)))+' of '+str(len(rows))+' records, alphabetically. Search or download for the complete selection.</p><div class="results">'+''.join(record_html(r,source_map[r['source_id']],'../../') for r in rows[:40])+'</div><h2>Questions to take to the source</h2><ul>'+''.join('<li>'+h(q)+'</li>' for q in config['questions'])+'</ul><h2>Sources and dates</h2>'+sources_html(used)+related
  if name in ('bc','bc-vancouver','bc-surrey'):
   maps=''.join(f'<li><a href="../../catchments/{key}/">{h(school["name"])} catchment map</a></li>' for key,school in school_maps.items() if name=='bc' or name=='bc-'+slug(school['district']))
   links='<p><a href="../../catchments/">Find the Surrey or Vancouver elementary and secondary catchments for an address</a></p>'
   if maps:links+='<ul>'+maps+'</ul>'
   body=body.replace('<h2>Questions to take',links+'<h2>Questions to take',1)
  page='<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+h(title)+' · CoolCode</title><meta name="description" content="'+h(str(len(rows))+' '+config['noun']+' in '+label+'. Search official snapshots, compare records and export sources.',quote=True)+'"><link rel="stylesheet" href="../../style.css?v=answers"><link rel="icon" href="../../favicon.svg?v=2"><meta name="theme-color" content="#173e92"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="'+tool['id']+'"><header><a href="../../">'+h(tool['title'])+'</a><a href="../">All community guides</a><a href="https://coolcode.ca/">CoolCode</a></header><main><p data-coolcode-commitments>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p>'+body+'</main><footer><a href="https://coolcode.ca/report/?tool='+tool['id']+'">Report an issue</a></footer></body></html>'
  page=add_search_metadata(page,dict(tool,url=route,title=title,description=str(len(rows))+' source records in '+label));(folder/'index.html').write_text(page);write_csv(folder/'records.csv',rows,source_map);urls.append(url)
 nav='<ul class="guide-list">'+''.join('<li><a href="'+name+'/">'+h(label)+'</a> · '+str(count)+'</li>' for name,label,count in directory)+'</ul>'
 dirpage='<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+h(tool['title'])+' community guides · CoolCode</title><meta name="description" content="Browse source-backed community directories, dated results and CSV downloads."><link rel="stylesheet" href="../style.css?v=answers"><link rel="icon" href="../favicon.svg?v=2"><meta name="theme-color" content="#173e92"><script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script></head><body><header><a href="../">'+h(tool['title'])+'</a><a href="https://coolcode.ca/">CoolCode</a></header><main><h1>Browse community guides</h1><p>These pages contain results from the same snapshots as the searchable directory. All other covered communities remain searchable in the tool.</p>'+nav+'<p class="notice">'+h(config['caution'])+'</p>'+related+'</main></body></html>'
 (out/'communities/index.html').write_text(add_search_metadata(dirpage,dict(tool,url=tool['url']+'communities/')));urls.append('https://coolcode.ca'+tool['url']+'communities/')
 main=main.replace('<!-- guide-links -->',nav.replace('href="','href="communities/'))
 # Visible initial examples work without JavaScript and are replaced after search loads.
 examples=[r for r in records if r['province']==config['default_province'] and slug(config['default_query']) in slug(r['community'])][:4]
 main=main.replace('<!-- initial-results -->',''.join(record_html(r,source_map[r['source_id']]) for r in examples));(out/'index.html').write_text(main)
 urls.extend(catchment_urls)
 (out/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+h(u)+'</loc></url>' for u in urls)+'</urlset>')
 (out/'data/build.json').write_text(json.dumps({'records':len(records),'community_guides':len(guides),'source_checked_at':capture['checked_at']}))
 print('Built',len(records),'records and',len(guides),'source-backed community guides')
if __name__=='__main__':build()
