"""Retrieve reviewed public sources, validate complete captures, then replace atomically."""
import csv,io,json,hashlib,re,time,zipfile,ssl
from urllib.error import HTTPError,URLError
from functools import lru_cache
from http.client import IncompleteRead
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlsplit
import xml.etree.ElementTree as ET
from additional_schools import manitoba_names, rotate_profiles, manitoba, saskatchewan, newfoundland, francophone
from provincial_schools import alberta, nova_scotia, prince_edward_island, retrieve_nova_scotia, retrieve_pei, new_brunswick, retrieve_nb, quebec

ROOT=Path(__file__).resolve().parents[1]
def open_directory(request):
 try:
  return urlopen(request,timeout=60)
 except URLError as error:
  # NLSchools sometimes omits its public intermediate. Keep full chain and
  # hostname verification. Never trust a leaf or an intermediate as a root.
  if (urlsplit(request.full_url).hostname!='nlschools.ca' or
      not isinstance(error.reason,ssl.SSLCertVerificationError) or
      error.reason.verify_code not in (20,21)):
   raise
 try:
  with urlopen('https://cacerts.digicert.com/ThawteG5TLSRSA4096SHA3842022CA1.crt',timeout=30) as response:
   issuer=response.read(32769)
 except (TimeoutError,URLError) as error:
  raise ValueError('Could not check the NLSchools intermediate certificate') from error
 if hashlib.sha256(issuer).hexdigest()!='48569c4fabff4e3aa22e0e19613e90da89aa2ee2469b0718695437f5384edc4c':
  raise ValueError('Review the NLSchools intermediate certificate')
 context=ssl.create_default_context()
 context.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN
 context.load_verify_locations(cadata=issuer)
 return urlopen(request,timeout=60,context=context)

NL_URL='https://nlschools.ca/schools/schooldirectory.jsp'

def nl_timeout(error):
 return isinstance(error,TimeoutError) or (isinstance(error,URLError) and
        not isinstance(error,HTTPError) and isinstance(error.reason,TimeoutError))

def publisher_restriction(error):
 return isinstance(error,HTTPError) and (error.code in (401,403,429,451)
        or any(key.lower()=='retry-after' for key in (error.headers or {})))

def retryable_download(error):
 if isinstance(error,HTTPError):
  # Defer to a future refresh when the publisher specifies a wait.
  return error.code in (408,500,502,503,504) and not publisher_restriction(error)
 cause=error.reason if isinstance(error,URLError) else error
 return isinstance(cause,(TimeoutError,ConnectionError,IncompleteRead))

def fetch(url):
 first_failure=None
 for attempt in range(3):
  try:
   with open_directory(Request(url,headers={'User-Agent':'CoolCode directory importer (+https://coolcode.ca/)'})) as r:
    b=r.read(150_000_001)
    if len(b)>150_000_000:raise ValueError('Source exceeds reviewed size limit')
    return b,dict(r.headers)
  except (URLError,TimeoutError,ConnectionError,IncompleteRead) as error:
   if not retryable_download(error):raise
   # A later timeout must not conceal a directory error on an earlier attempt.
   if url==NL_URL and not nl_timeout(error) and first_failure is None:first_failure=error
   if attempt==2:
    if first_failure is not None and nl_timeout(error):raise first_failure
    raise
   time.sleep(2**(attempt+1))

def text(x):return '' if x is None else str(x).strip()
def number(x):
 try:return float(x)
 except (ValueError,TypeError):return None
def safe_url(x):
 x=text(x)
 if x and not re.match(r'^https?://',x,re.I):x='https://'+x
 p=urlsplit(x)
 return x if p.scheme in ('https','http') and p.netloc and not p.username and not any(c.isspace() for c in x) else ''
def csv_rows(b):
 try:s=b.decode('utf-8-sig')
 except UnicodeDecodeError:s=b.decode('cp1252')
 return list(csv.DictReader(io.StringIO(s)))
def xlsx_rows(b, header=None):
 ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  ss=[''.join(x.itertext()) for x in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si',ns)] if 'xl/sharedStrings.xml' in z.namelist() else []
  rows=[]
  for row in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//s:row',ns):
   d={}
   for c in row:
    col=re.sub(r'\d','',c.attrib['r']);v=c.findtext('s:v',default='',namespaces=ns)
    d[col]=ss[int(v)] if c.get('t')=='s' else (''.join(c.find('s:is',ns).itertext()) if c.get('t')=='inlineStr' else v)
   rows.append(d)
  if header:
   first=next((i for i,row in enumerate(rows) if row.get('A')==header),None)
   if first is None:raise ValueError("Missing spreadsheet header: "+header)
   headers=rows[first]
   return [{name:r.get(col,'') for col,name in headers.items() if name} for r in rows[first+1:] if r.get('A')]
  return [{rows[0][k]:r.get(k,'') for k in rows[0]} for r in rows[1:] if r.get('E')]

def base(s,key,name,province,city,kind,address='',postal='',operator='',phone='',url='',programs=None,details=None,lat=None,lon=None,aliases=''):
 if not text(key) or not text(name):raise ValueError('Missing source ID or name')
 return dict(id=s['id']+'-'+text(key),name=text(name),province=province,community=text(city) or 'Not reported',kind=text(kind) or 'Not reported',address=text(address),postal=text(postal),operator=text(operator),phone=text(phone),record_url=safe_url(url),programs=programs or [],details={k:text(v) or 'Not reported' for k,v in (details or {}).items()},latitude=number(lat),longitude=number(lon),aliases=text(aliases),source_id=s['id'])

@lru_cache(maxsize=1)
def fetch_odef(url):
 return fetch(url)

def parse(s,b):
 kind=s['kind'];out=[]
 if kind=='bc_school':
  for r in csv_rows(b):
   programs=[label for key,label in [('HAS_CORE_FRENCH','Core French'),('HAS_EARLY_FRENCH_IMMERSION','Early French immersion'),('HAS_LATE_FRENCH_IMMERSION','Late French immersion'),('HAS_PROG_FRANCOPHONE','Francophone program')] if r[key]=='YES']
   out.append(base(s,r['MINCODE'],r['SCHOOL_NAME'],'BC',r['PHYSICAL_ADDRESS_CITY'],r['SCHOOL_EDUCATION_LEVEL'],r['STREET_ADDRESS'],r['ADDRESS_POSTAL_CODE'],r['DISTRICT_NAME'],url='https://studentsuccess.gov.bc.ca/school/'+r['MINCODE'],programs=programs,details={'School number':r['MINCODE'],'School year':r['SCHOOL_YEAR'],'Sector':r['PUBLIC_OR_INDEPENDENT'],'Facility type':r['FACILITY_TYPE'],'Exact grades':'Not supplied in this source','French programs':', '.join(programs) or 'No YES indicators in this source'},lat=r['LATITUDE'],lon=r['LONGITUDE']))
 elif kind=='on_school':
  for r in xlsx_rows(b):
   if not r.get('School Number'):continue
   extract=number(r.get('Extract Date'));extract=(datetime(1899,12,30)+timedelta(days=extract)).date().isoformat() if extract else r.get('Extract Date','')
   out.append(base(s,r['School Number'].zfill(6),r['School Name'],'ON',r.get('City') or r.get('Municipality'),r['School Level'],r['Street'],r['Postal Code'],r['Board Name'],r['Phone Number'],r.get('School Website') or r.get('Board Website'),programs=[r['School Language']+' instruction'] if r['School Language'] else [],details={'School number':r['School Number'].zfill(6),'School year':'2024/2025','Grades':r['Grade Range'],'Language':r['School Language'],'Sector':r['School Type'],'Enrolment (published; not capacity)':r['Enrolment'],'Source extract date':extract,'Board website':safe_url(r['Board Website'])},lat=r.get('Latitude'),lon=r.get('Longitude')))
 elif kind=='odef_school':
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   entries=csv_rows(z.read('ODEF_v3.0.1/odef_v3_0_1.csv'))
  def clean(v):return '' if text(v)=='..' else text(v)
  for row in entries:
   if row['source_id']!=s['odef_source'] or row['province_code']!=s['province']:continue
   r={k:clean(v) for k,v in row.items()}
   point=re.fullmatch(r'POINT \(([-.0-9]+) ([-.0-9]+)\)',r['geometry'])
   grades=' – '.join(filter(None,[r['min_grade'],r['max_grade']]))
   programs=[label for key,label in [('french_immersion','French immersion'),('early_immersion','Early French immersion'),('middle_immersion','Middle French immersion'),('late_immersion','Late French immersion')] if r[key]=='1']
   out.append(base(s,r['unique_id'],r['facility_name'],s['province'],r['addressLocality'] or r['csdname'],r['facility_type'] or 'School',r['streetAddress'] or r['full_address'],r['postalCode'],r['authority_name'],url=s['official'],programs=programs,details={'Grades (historical)':grades,'Source directory date':r['date_updated'],'School number':r['school_id'],'Community basis':'Published locality' if r['addressLocality'] else 'Census subdivision','Current status':'Check territorial directory'},lat=point[2] if point else None,lon=point[1] if point else None,aliases=r['csdname']))
 elif kind=='sk_school':
  out=[base(s,url=s['url'],**fields) for fields in saskatchewan(csv_rows(b))]
 elif kind=='fr_school':
  out=[base(s,**fields) for fields in francophone(b)]
 elif kind=='nl_school':
  out=[base(s,**fields) for fields in newfoundland(b)]
 elif kind=='ab_school':
  out=[base(s,**fields) for fields in alberta(xlsx_rows(b,header="School Code"))]
 elif kind=='ns_school':
  out=[base(s,**fields) for fields in nova_scotia(json.loads(b))]
 elif kind=='nb_school':
  out=[base(s,**fields) for fields in new_brunswick(json.loads(b))]
 elif kind=='qc_school':
  out=[base(s,**fields) for fields in quebec(json.loads(b)['features'])]
 elif kind=='pe_school':
  out=[base(s,**fields) for fields in prince_edward_island(json.loads(b)["features"])]
 elif kind=='bc_care':
  for r in csv_rows(b):
   services=[label for key,label in [('SENIOR_ASSISTED_LIVING','Seniors assisted living'),('MENTAL_HEALTH','Mental health'),('SUPPORTIVE_RECOVERY','Supportive recovery')] if r[key]=='Y']
   key=hashlib.sha256((r['BUSINESS_NAME']+'|'+r['STREET_ADDRESS']+'|'+r['CITY']).encode()).hexdigest()[:16]
   details={'Source edition':'August 2022 — verify current registration','Health authority':r['HEALTH_AUTHORITY'],'Services':', '.join(services),'Senior public units':r['SENIOR_PUBLIC_UNITS'],'Senior private-pay units':r['SENIOR_PRIVATE_PAY_UNITS'],'Mental-health public units':r['MENTAL_HEALTH_PUBLIC_UNITS'],'Mental-health private-pay units':r['MENTAL_HEALTH_PRIVATE_PAY_UNITS'],'Recovery public units':r['SUPPORTIVE_RECOVERY_PUBLIC_UNITS'],'Recovery private-pay units':r['SUPPORTIVE_RECOVERY_PRIVATE_PAY_UNITS']}
   out.append(base(s,key,r['BUSINESS_NAME'],'BC',r['CITY'],r['TYPE'],r['STREET_ADDRESS'],r['POSTAL_CODE'],r['OPERATOR_NAME'],r['BUSINESS_PHONE'],'https://connect.health.gov.bc.ca/assisted-living',services,details,r['LATITUDE'],r['LONGITUDE']))
 elif kind=='ns_care':
  for r in json.loads(b):
   out.append(base(s,r.get('facility_id') or hashlib.sha256((r['facility_name']+r['address']).encode()).hexdigest()[:16],r['facility_name'],'NS',r['town'],r['facility_type'],r['address'],r['postal_code'],url=s['page'],details={'Nursing-home beds':r.get('nursing_homes_nh_no_of_beds'),'Nursing-home respite beds':r.get('nursing_homes_nh_no_of_respite_beds'),'Residential-care beds':r.get('residential_care_facilities_rcf_no_of_beds'),'Residential-care respite beds':r.get('rcf_respite_beds'),'Single Entry Access participation':r.get('single_entry_access_sea_participating'),'Zone':r.get('zone')},lat=r.get('y_coordinate'),lon=r.get('x_coordinate')))
 elif kind=='on_care':
  for f in json.loads(b)['features']:
   r=f['attributes'];g=f.get('geometry') or {};date=r.get('EFFECTIVE_DATETIME');date=datetime.fromtimestamp(date/1000,timezone.utc).date().isoformat() if date else 'Not reported'
   out.append(base(s,r['OGF_ID'],r['ENGLISH_NAME'],'ON',r['COMMUNITY'],r['SERVICE_TYPE'],' '.join(filter(None,[r['ADDRESS_LINE_1'],r['ADDRESS_LINE_2']])),r['POSTAL_CODE'],url=('https://www.rhra.ca/en/retirement-home-database/' if r['SERVICE_TYPE']=='Licensed Retirement Home' else 'https://www.ontario.ca/page/long-term-care-ontario'),details={'Source provider identifier':r['MOH_SERVICE_PROVIDER_IDENT'],'Source effective date':date,'Care type detail':r['SERVICE_TYPE_DETAIL'],'Beds / current vacancies':'Not supplied','Inspection findings':'Not imported; consult the official home directory'},lat=g.get('y'),lon=g.get('x'),aliases=r.get('FRENCH_NAME')))
 elif kind=='qc_trade':
  for obj in json.loads(b)['Liste Licence']:
   r=obj['Licence'];codes=sorted(set(text(x.get('Sous-catégories')) for x in (r['Catégories et sous-catégories'] or []) if x.get('Sous-catégories') and x.get('Categorie')))
   other_codes=sorted(set(text(x.get('Sous-catégories')) for x in (r['Catégories et sous-catégories'] or []) if x.get('Sous-catégories') and not x.get('Categorie')))
   aliases='; '.join(text(x.get('Autre nom')) for x in r.get('Autre nom') or [])
   out.append(base(s,r['Numéro de licence'],(r["Nom de l'intervenant"] or "Name not supplied by publisher"),'QC',r['Municipalité'],r['Type de licence'],r['Adresse'],phone=r['Numéro de téléphone'],url='https://www.rbq.gouv.qc.ca/vous-etes/citoyen/verifier-la-licence-dun-entrepreneur/',programs=codes,details={'Licence number':r['Numéro de licence'],'Published status':r['Statut de la licence'],'Restriction':r['Restriction'],'Restriction begins':r['Date de début de la restriction'],'Restriction ends':r['Date de fin de la restriction'],'Issued':r['Date de délivrance'],'Annual payment date (not expiry)':r['Date du paiement annuel'],'Work subcategory codes':', '.join(codes),'Other published qualification codes':', '.join(other_codes),'NEQ':r['NEQ'],'Administrative region':r['Région administrative'],'Other business names':aliases},aliases=aliases))
 else:raise ValueError('Unreviewed parser: '+kind)
 return out

BOARD_PAGE='https://csfp.nl.ca/wp-json/wp/v2/pages/4859'

def retrieve_board(s,meta):
 # Both views must supply the full map and linked directory independently.
 def complete(raw):
  rows=parse(s,raw)
  if len(rows)<s['minimum']:raise ValueError('Incomplete French school directory')
  return rows
 url=s['url']
 try:
  raw,headers=fetch(url)
  rows=complete(raw)
 except (ValueError,OSError,IncompleteRead) as exc:
  if publisher_restriction(exc):raise  # The alternate page uses the same host.
  print(f'::warning::French school directory HTML unavailable or incomplete ({type(exc).__name__}). Checking the board’s published JSON page.')
  url=BOARD_PAGE
  raw,headers=fetch(url)
  page=json.loads(raw)
  if (page.get('id')!=4859 or page.get('link')!=s['url'] or page.get('slug')!='nos-ecoles'
      or page.get('status')!='publish' or page.get('type')!='page'
      or page.get('content',{}).get('protected') is not False):
   raise ValueError('Unexpected French school board page')
  rows=complete(page['content']['rendered'].encode('utf-8'))
 meta.update(download_url=url,http_last_modified=headers.get('Last-Modified'),
             retrieved_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
             sha256=hashlib.sha256(raw).hexdigest())
 return rows,meta

def retrieve(s,profiles=None):
 meta=dict(s);meta.pop('minimum',None)
 if s['kind']=='fr_school':return retrieve_board(s,meta)
 if s['kind'] in ('ns_school','pe_school','nb_school'):
  get={'nb_school':retrieve_nb,'ns_school':retrieve_nova_scotia,'pe_school':retrieve_pei}[s['kind']]
  raw,source_fields=get(s,fetch)
  meta.update(source_fields)
  meta['retrieved_at']=datetime.now(timezone.utc).isoformat(timespec='seconds')
  meta['sha256']=hashlib.sha256(raw).hexdigest()
  return parse(s,raw),meta
 if s.get('api'):
  d=json.loads(fetch(s['api'])[0])['result']
  candidates=[x for x in d['resources'] if x['id']==s['resource_id']]
  if len(candidates)!=1:raise ValueError('Missing or ambiguous school directory resource')
  resource=candidates[0]
  url=resource['url'];meta['resource_modified']=resource.get('last_modified');meta['licence']=d.get('license_title') or s['licence']
 elif s['kind']=='on_care':
  params={'f':'json','where':"SERVICE_TYPE IN ('Long-Term Care Home','Licensed Retirement Home')",'outFields':'*','returnGeometry':'true','outSR':4326,'orderByFields':'OBJECTID','resultRecordCount':1000}
  features=[];offset=0
  count=json.loads(fetch(s['url']+'/query?'+urlencode({'f':'json','where':params['where'],'returnCountOnly':'true'}))[0])['count']
  while True:
   params['resultOffset']=offset;d=json.loads(fetch(s['url']+'/query?'+urlencode(params))[0])
   if 'error' in d:raise ValueError(d['error'])
   batch=d['features'];features.extend(batch)
   if not d.get('exceededTransferLimit'):break
   if not batch:raise ValueError('ArcGIS pagination stopped early')
   offset+=len(batch)
  if len(features)!=count:raise ValueError('ArcGIS completeness count changed or truncated')
  b=json.dumps({'features':features}).encode();meta['download_url']=s['url']+'/query?'+urlencode(dict(params,resultOffset=0));meta['source_modified']=None
  return parse(s,b),dict(meta,retrieved_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),sha256=hashlib.sha256(b).hexdigest())
 else:url=s['url']
 b,h=fetch_odef(url) if s['kind']=='odef_school' else fetch(url)
 if s.get('api') and s['kind'] in ('bc_school','on_school'):
  # Both CKAN entries specify the byte count of the actual CSV or XLSX.
  size=resource.get('size')
  if type(size) is not int or size<=0 or len(b)!=size:
   raise ValueError('File size differs from the published school directory: '+s['id'])
 meta['download_url']=url;meta['http_last_modified']=h.get('Last-Modified');meta['retrieved_at']=datetime.now(timezone.utc).isoformat(timespec='seconds');meta['sha256']=hashlib.sha256(b).hexdigest()
 if s.get('metadata_url'):
  d=json.loads(fetch(s['metadata_url'])[0]);meta['resource_modified']=datetime.fromtimestamp(d['rowsUpdatedAt'],timezone.utc).isoformat(timespec='seconds')
 if s['kind']=='mb_school':
  names=manitoba_names(b)
  if len(names)<s['minimum']:raise ValueError('Incomplete Manitoba index')
  updated=rotate_profiles(names,profiles or {},s['profiles_per_check'],fetch)
  if profiles is not None:profiles.clear();profiles.update(updated)
  rows=[base(s,**fields) for fields in manitoba(names,updated)]
  dates=sorted(x['checked'][:10] for x in updated.values())
  meta['edition']='Directory index with profiles checked '+dates[0]+' to '+dates[-1]
  return rows,meta
 if s['kind']=='sk_school':
  from email.utils import parsedate_to_datetime
  modified=next((v for k,v in h.items() if k.lower()=='last-modified'),None)
  if not modified:raise ValueError('Missing Saskatchewan file date')
  day=parsedate_to_datetime(modified).date().isoformat()
  meta.update(resource_modified=day,edition='Saskatchewan registry file dated '+day+' · check current status')
 rows=parse(s,b)
 if s['kind']=='nl_school':meta['archive_sha256']=nl_seal(meta,rows)
 if s['kind']=='qc_school':
  dates={f['properties']['DT_MAJ_GDUNO'] for f in json.loads(b)['features']}
  if len(dates)!=1:raise ValueError('Multiple or missing Québec directory dates')
  meta['edition']='Public school offices dated '+datetime.strptime(dates.pop(),'%Y%m%d').date().isoformat()
 if s['kind']=='ab_school':
  dates={r['details']['Source extract date'] for r in rows}
  if len(dates)!=1:raise ValueError('Multiple or missing Alberta extract dates')
  meta['edition']='School Information Report extracted '+dates.pop()
 return rows,meta

def validate(records,sources,config,previous=None):
 ids=[r['id'] for r in records]
 if len(ids)!=len(set(ids)):raise ValueError('Duplicate record identifiers')
 known={s['id'] for s in sources}
 for r in records:
  if not r['name'] or r['source_id'] not in known:raise ValueError('Invalid record provenance')
  if r['latitude'] is not None and not -90<=r['latitude']<=90:raise ValueError('Invalid latitude')
  if r['longitude'] is not None and not -180<=r['longitude']<=180:raise ValueError('Invalid longitude')
 for s in config['sources']:
  count=sum(r['source_id']==s['id'] for r in records)
  if count<s['minimum']:raise ValueError('Incomplete source: '+s['id'])
  old=sum(r['source_id']==s['id'] for r in (previous or {}).get('records',[]))
  if old and count<old*config['minimum_retained_fraction']:raise ValueError('Unexpected source shrink: '+s['id'])
def retain_alberta(source,previous,error):
 """Keep one intact workbook edition during the province's HTTP 503 outage."""
 if (source['id']!='ab-schools' or source['kind']!='ab_school' or
     error.code!=503 or error.url!=source['url'] or not previous):
  raise error
 saved,=[s for s in previous['sources'] if s['id']==source['id']]
 rows=[r for r in previous['records'] if r['source_id']==source['id']]
 attempted_at=datetime.now(timezone.utc).isoformat(timespec='seconds')
 if (any(saved.get(k)!=v for k,v in source.items() if k!='minimum')
    or saved['download_url']!=error.url or saved['records']!=len(rows)
    or len(rows)<source['minimum'] or not re.fullmatch('[0-9a-f]{64}',saved['sha256'])
    or datetime.fromisoformat(saved['retrieved_at'])>=datetime.fromisoformat(attempted_at)
    or any(r['province']!='AB' or not r['id'].startswith('ab-schools-')
           or saved['edition']!='School Information Report extracted '+r['details']['Source extract date']
           for r in rows)):
  raise ValueError('Cannot confirm the retained Alberta directory') from error
 print(f"::warning::ab-schools HTTP 503. Keeping {len(rows)} records retrieved {saved['retrieved_at']}. All-source freshness remains limited by this check.",flush=True)
 return rows,dict(saved,retained={'attempted_at':attempted_at,'http_status':503})

# The last pre-seal capture was checked against all 250 NLSchools rows.
# Its original file hash, retrieval time and every parsed field are covered.
NL_LEGACY_SEAL='1b2020f7ba34462c192d1e01ea6e4d38ea459b21beb27da284b0abbe15b0bea2'

def nl_seal(saved,rows):
 fields={k:v for k,v in saved.items() if k not in ('records','retained','archive_sha256')}
 return hashlib.sha256(json.dumps([fields,rows],sort_keys=True,separators=(',',':')).encode()).hexdigest()

def check_nl(source,saved,rows):
 now=datetime.now(timezone.utc)
 retrieved=datetime.fromisoformat(saved['retrieved_at'])
 if (source['id']!='nl-schools' or source['kind']!='nl_school' or source['url']!=NL_URL
    or any(saved.get(k)!=v for k,v in source.items() if k!='minimum')
    or saved['download_url']!=NL_URL or saved.get('independent_checked_at') is not None
    or type(saved['records']) is not int or saved['records']!=len(rows) or len(rows)<source['minimum']
    or not retrieved.tzinfo or retrieved>now or not re.fullmatch('[0-9a-f]{64}',saved['sha256'])
    or len({r['id'] for r in rows})!=len(rows) or len({r['record_url'] for r in rows})!=len(rows)
    or any(r['province']!='NL' or r['source_id']!='nl-schools' or r['kind']!='NLSchools'
           or not re.fullmatch(r'nl-schools-[0-9]+',r['id'])
           or r['id']!='nl-schools-'+r['details']['Department ID']
           or not re.fullmatch(r'https://nlschools[.]ca/schools/schoolprofile[.]jsp[?]id=[0-9]+',r['record_url'])
           for r in rows)
    or saved.get('archive_sha256',NL_LEGACY_SEAL)!=nl_seal(saved,rows)):
  raise ValueError('Cannot confirm the NLSchools directory')
 if 'retained' in saved:
  outage=saved['retained']
  if not isinstance(outage,dict) or set(outage)!={'reason','attempted_at'} or outage['reason']!='timeout':
   raise ValueError('Unexpected NLSchools retention reason')
  attempted=datetime.fromisoformat(outage['attempted_at'])
  if not attempted.tzinfo or not retrieved<attempted<=now:
   raise ValueError('Invalid NLSchools timeout date')

def retain_nl(source,previous,error):
 if (source['id']!='nl-schools' or source['kind']!='nl_school' or source['url']!=NL_URL
    or source.get('api') or not previous or not nl_timeout(error)):
  raise error
 saved,=[s for s in previous['sources'] if s['id']==source['id']]
 rows=[r for r in previous['records'] if r['source_id']==source['id']]
 check_nl(source,saved,rows)
 attempted_at=datetime.now(timezone.utc).isoformat(timespec='seconds')
 meta=dict(saved,retained={'attempted_at':attempted_at,'reason':'timeout'})
 check_nl(source,meta,rows)
 print(f"::warning::nl-schools timed out. Keeping {len(rows)} records retrieved {saved['retrieved_at']}.",flush=True)
 return rows,meta

def source_summary(source):
 summary={k:source.get(k) for k in ('id','records','retrieved_at','resource_modified','edition')}
 if 'retained' in source:summary['retained']=source['retained']
 if 'independent_checked_at' in source:summary['independent_checked_at']=source['independent_checked_at']
 return summary

def write_directory(path,capture):
 path.parent.mkdir(exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(capture,ensure_ascii=False,separators=(',',':'))+'\n');tmp.replace(path)
 (path.parent/'status.json').write_text(json.dumps({'checked_at':capture['checked_at'],'records':len(capture['records']),'sources':[source_summary(s) for s in capture['sources']]},ensure_ascii=False,indent=2)+'\n')

def main():
 config=json.loads((ROOT/'config.json').read_text());path=ROOT/'web/data/latest.json';previous=json.loads(path.read_text()) if path.exists() else None
 profile_path=path.parent/'mb-profiles.json'
 profiles=json.loads(profile_path.read_text()) if profile_path.exists() else {}
 records=[];sources=[]
 for s in config['sources']:
  try:
   rows,meta=retrieve(s,profiles)
  except HTTPError as error:
   try:
    rows,meta=retain_alberta(s,previous,error)
   except HTTPError:
    print(f"::error::{s['id']} directory refresh failed with HTTP {error.code}. The saved directory was not replaced.",flush=True)
    raise
  except (URLError,TimeoutError) as error:
   rows,meta=retain_nl(s,previous,error)
  records.extend(rows);sources.append(dict(meta,records=len(rows)));print(s['id'],len(rows),flush=True)
 validate(records,sources,config,previous)
 capture={'schema':1,'checked_at':min((s['retrieved_at'] for s in sources),key=datetime.fromisoformat),'sources':sources,'records':records}
 write_directory(path,capture)
 if profiles:
  tmp=profile_path.with_suffix('.tmp');tmp.write_text(json.dumps(profiles,ensure_ascii=False,sort_keys=True,indent=2)+'\n');tmp.replace(profile_path)
 print('Validated',len(records),'records. Retained directories:',[s['id'] for s in sources if 'retained' in s])
if __name__=='__main__':main()
