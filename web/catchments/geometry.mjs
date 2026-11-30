// Distances here are in decimal degrees. The tolerance only absorbs floating point
// noise on a segment; it never expands a catchment by the width of a street.
const EPSILON = 1e-10;
function ringRelation([x, y], ring) {
  let inside = false;
  for (let i = 1; i < ring.length; i++) {
    const [a, b] = ring[i - 1], [c, d] = ring[i];
    const dx = c - a, dy = d - b;
    if (x >= Math.min(a, c) - EPSILON && x <= Math.max(a, c) + EPSILON &&
        y >= Math.min(b, d) - EPSILON && y <= Math.max(b, d) + EPSILON &&
        Math.abs((x - a) * dy - (y - b) * dx) <= EPSILON * Math.hypot(dx, dy)) {
      return 'boundary';
    }
    if ((b > y) !== (d > y) && x < a + (y - b) * dx / dy) inside = !inside;
  }
  return inside ? 'inside' : 'outside';
}

export function relation(point, polygons) {
  let touches = false;
  for (const [shell, ...holes] of polygons) {
    const outer = ringRelation(point, shell);
    if (outer === 'outside') continue;
    if (outer === 'boundary') { touches = true; continue; }
    const inner = holes.map(hole => ringRelation(point, hole));
    if (inner.includes('boundary')) touches = true;
    else if (!inner.includes('inside')) return 'inside';
  }
  return touches ? 'boundary' : 'outside';
}

export function lookup(layers, point) {
  const matches = [];
  for (const layer of layers) {
    const schools = new Map();
    for (const feature of layer.features) {
      const status = relation(point, feature.polygons);
      if (status !== 'outside' && schools.get(feature.name) !== 'inside') schools.set(feature.name, status);
    }
    for (const [name, status] of schools) {
      matches.push({district: layer.district, level: layer.level, name, status});
    }
  }
  return matches;
}

export function parsePoint(raw) {
  const match = /^\s*([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)\s*$/.exec(raw);
  if (!match) return null;
  const [, lat, lon] = match.map(Number);
  return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? [lon, lat] : null;
}

export function civicMatches(features) {
  return features.filter(({properties: p, geometry: g}) =>
    ['CIVIC_NUMBER','UNIT','SITE'].includes(p?.matchPrecision) && p.civicNumber != null &&
    ['Surrey','Vancouver','White Rock','University Endowment Lands'].includes(p.localityName) &&
    g?.type === 'Point' && g.coordinates.length >= 2 && g.coordinates.slice(0, 2).every(Number.isFinite));
}
