import {civicMatches, lookup, parsePoint} from './geometry.mjs';

const $ = id => document.getElementById(id);
const svg = (tag, attrs) => {
  const item = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attrs)) item.setAttribute(key, value);
  return item;
};
function el(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function mapProjection(features) {
  let west = Infinity, east = -Infinity, north = -Infinity, south = Infinity;
  for (const {polygons} of features) for (const rings of polygons) for (const [lon, lat] of rings[0]) {
    west = Math.min(west, lon); east = Math.max(east, lon);
    north = Math.max(north, lat); south = Math.min(south, lat);
  }
  const midLon = (west + east) / 2, midLat = (north + south) / 2;
  const cos = Math.cos(midLat * Math.PI / 180);
  const scale = Math.min(670 / ((east - west) * cos), 370 / (north - south));
  return {
    project: ([lon, lat]) => [350 + (lon - midLon) * scale * cos, 200 - (lat - midLat) * scale],
    unproject: (x, y) => [midLon + (x - 350) / (scale * cos), midLat - (y - 200) / scale],
  };
}

async function start() {
  // Prevent accidental form navigation (including with slow or failed data downloads).
  for (const form of document.querySelectorAll('form')) form.addEventListener('submit', e => e.preventDefault());
  const response = await fetch('../data/catchments.json');
  if (!response.ok) throw Error('Missing boundary capture');
  const data = await response.json();
  const map = $('map'), hits = $('address-hits');
  let selection, matches, projection, request;
  for (const name of Object.keys(data.districts)) $('map-district').add(new Option(name,name));

  function draw() {
    const layer = data.layers.find(l => l.district === $('map-district').value && l.level === $('map-level').value);
    projection = mapProjection(layer.features);
    const title = svg('title',{id:'map-desc'});
    title.textContent = layer.district + ' ' + layer.level.toLowerCase() + ' catchments · ' + layer.edition;
    const fragment = document.createDocumentFragment();
    fragment.append(title);
    const highlighted = new Set(matches.filter(m => m.district === layer.district && m.level === layer.level).map(m => m.name));
    for (const {name, polygons} of layer.features) {
      const path = polygons.flatMap(poly => poly.map(ring =>
        'M' + ring.map(p => projection.project(p).map(v => v.toFixed(2)).join(',')).join('L') + 'Z')).join(' ');
      const item = svg('path',{d:path,'fill-rule':'evenodd',class:'area'+(highlighted.has(name)?' match':'')});
      const label = svg('title',{}); label.textContent = name; item.append(label); fragment.append(item);
    }
    const [cx, cy] = projection.project(selection.point);
    if (cx >= 0 && cx <= 700 && cy >= 0 && cy <= 400) fragment.append(svg('circle',{class:'pin',cx,cy,r:5.5}));
    map.replaceChildren(fragment);
  }

  function check(point, label, district) {
    selection = {point,label};
    matches = lookup(data.layers, point);
    const summary = $('matches');
    summary.replaceChildren();
    $('coords').value = point[1].toFixed(7) + ', ' + point[0].toFixed(7);
    $('selected-place').textContent = label;
    if (district || matches[0]) $('map-district').value = district || matches[0].district;
    for (const m of matches) {
      const article = el('article','');
      const layer = data.layers.find(l => l.district === m.district && l.level === m.level);
      const where = m.status === 'boundary' ? 'On boundary' : 'Inside published area';
      const link = el('a',m.district + ' school registration');
      link.href = data.districts[m.district].registration;
      article.append(el('p',m.district + ' · ' + m.level,'eyebrow'),el('h3',m.name),el('p',where+' · '+layer.edition),link);
      summary.append(article);
    }
    const msg = !matches.length ? 'No published catchment covers this point in the four saved layers.' :
      matches.some(m => m.status === 'boundary') ? 'This point touches a published boundary. Confirm the exact address with the district.' :
      'Found ' + matches.length + ' published catchment ' + (matches.length === 1 ? 'match.' : 'matches.');
    $('catch-status').textContent = msg;
    if (!matches.length) summary.append(el('p','Check the coordinates and the district’s locator. Other districts have no boundary data here.'));
    draw();
  }

  function resetAddress() {
    request?.abort();
    hits.replaceChildren();
  }

  function showExample(key) {
    const x = data.examples[key];
    resetAddress();
    $('address').value = '';
    check(x.point,x.name,x.district);
  }
  for (const button of document.querySelectorAll('[data-example]')) button.onclick = () => showExample(button.dataset.example);
  $('coord-form').onsubmit = e => {
    e.preventDefault();
    resetAddress();
    const point = parsePoint($('coords').value);
    if (!point) { $('catch-status').textContent = 'Enter latitude, then longitude, separated by a comma.'; return; }
    check(point,'Selected coordinates');
  };
  $('map-district').onchange = draw;
  $('map-level').onchange = draw;
  map.addEventListener('click', event => {
    const screen = map.getScreenCTM();
    if (!screen) return;
    resetAddress();
    const {x,y} = new DOMPoint(event.clientX,event.clientY).matrixTransform(screen.inverse());
    check(projection.unproject(x,y),'Selected map point',$('map-district').value);
  });
  $('address').oninput = resetAddress;
  $('address-form').onsubmit = async event => {
    event.preventDefault();
    resetAddress();
    const input = $('address').value.trim();
    if (!input) return;
    request = new AbortController();
    const active = request;
    const url = new URL('https://geocoder.api.gov.bc.ca/addresses.json');
    url.search = new URLSearchParams({addressString:input,maxResults:'5',outputSRS:'4326'});
    hits.textContent = 'Looking up this address with the BC Address Geocoder…';
    try {
      const r = await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal:active.signal});
      if (!r.ok) throw Error('Geocoder unavailable');
      const candidates = civicMatches((await r.json()).features);
      if (active.signal.aborted) return;
      hits.replaceChildren();
      hits.append(el('p',candidates.length ? 'Select the matching civic address to check its catchments.' :
        'No matching civic address found in these districts. Include the street number and city, or use a map point.'));
      for (const f of candidates) {
        const button = el('button',f.properties.fullAddress);
        button.type = 'button';
        button.onclick = () => { resetAddress(); check(f.geometry.coordinates,f.properties.fullAddress); };
        hits.append(button);
      }
    } catch {
      if (!active.signal.aborted) hits.textContent = 'Address service unavailable. Coordinates and map picks still work.';
    }
  };
  const key = new URLSearchParams(location.search).get('example');
  showExample(Object.hasOwn(data.examples,key) ? key : Object.keys(data.examples)[0]);
  $('lookup-controls').disabled = false;
  $('map-controls').disabled = false;
}

start().catch(() => { $('catch-status').textContent = 'Boundary files could not load. The published landmark guides below remain available.'; });
