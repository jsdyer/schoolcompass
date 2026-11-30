import {readFileSync} from 'node:fs';
import {lookup} from '../web/catchments/geometry.mjs';
const data = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const rows = {};
for (const [slug, example] of Object.entries(data.examples)) {
  rows[slug] = lookup(data.layers, example.point);
}
process.stdout.write(JSON.stringify(rows));
