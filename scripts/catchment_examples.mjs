import {readFileSync} from 'node:fs';
import {lookup} from '../web/catchments/geometry.mjs';
const data = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const rows = {};
const campuses = JSON.parse(process.argv[3] || '{}');
for (const [slug, example] of Object.entries({...data.examples, ...campuses})) {
  rows[slug] = lookup(data.layers, example.point);
}
process.stdout.write(JSON.stringify(rows));
