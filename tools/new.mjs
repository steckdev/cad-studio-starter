#!/usr/bin/env node
/**
 * Scaffold a new model directory under models/<slug>/ with model.json + starter file.
 *
 * Usage:
 *   npm run new -- my-cool-holder
 *   npm run new -- my-bracket --engine sculta
 */
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { MODELS_DIR } from './config.mjs';

const args = process.argv.slice(2);
let slug = null;
let engine = 'openrscad';
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--engine' && args[i + 1]) engine = args[++i];
  else if (!args[i].startsWith('-') && !slug) slug = args[i];
}

if (!slug) {
  console.error('Usage: npm run new -- <slug> [--engine openrscad|sculta]');
  process.exit(1);
}

const dir = join(MODELS_DIR, slug);
if (existsSync(dir)) {
  console.error(`Already exists: models/${slug}`);
  process.exit(1);
}
mkdirSync(dir, { recursive: true });

const ext = engine === 'sculta' ? 'sculta' : 'scad';
const entry = `${slug.replace(/-/g, '_')}.${ext}`;
const title = slug.replace(/[-_]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

const manifest = {
  slug,
  title,
  summary: 'Support-free 3D printable parametric design.',
  engine,
  entry,
  palette: 'clay',
  colorways: ['frost', 'champagne'],
  heroVariant: slug,
  variants: [{ id: slug, label: 'Standard', params: {} }],
  print: {
    nozzle: '0.4 mm',
    layerHeight: '0.20 mm',
    walls: 3,
    infill: '15% gyroid',
    supports: false,
    brim: false,
    filament: ['PLA Matte / Silk'],
  },
  makerworld: {
    category: 'Home & Decor',
    license: 'Standard Digital File License',
    tags: [slug, 'parametric', 'no-supports'],
  },
};

writeFileSync(join(dir, 'model.json'), JSON.stringify(manifest, null, 2) + '\n');

if (engine === 'sculta') {
  writeFileSync(join(dir, entry), `units("mm")\npart = box(40, 40, 20, z0=0) | bevel("bottom_rim", 0.5, segs=1) | align_z0(0)\n`);
} else {
  writeFileSync(join(dir, entry), `include <BOSL2/std.scad>\n\n/* [Dimensions] */\nsize = 40;\nheight = 20;\nbottom_chamfer = 0.5;\n\ncuboid([size, size, height], chamfer=bottom_chamfer, edges=BOTTOM, anchor=BOTTOM);\n`);
}

console.log(`CREATED models/${slug}/ (${entry} + model.json)`);
