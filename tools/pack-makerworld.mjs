#!/usr/bin/env node
/**
 * End-to-end MakerWorld release packager:
 *   1. Compiles all variants (build.mjs)
 *   2. Renders studio hero PNGs, colorways, SVG blueprint, GLB (render.mjs)
 *   3. Exports .3mf files via Sculta
 *   4. Generates copy-paste MakerWorld listing.md (title, description, print settings, tags)
 *   5. Assembles a clean drag-and-drop folder at dist/<slug>/makerworld/
 *
 * Usage:
 *   npm run pack -- starter-coaster
 *   npm run pack -- starter-coaster --size 1280 --open
 */
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { basename, join } from 'node:path';
import { DIST_DIR, ROOT, loadModel } from './config.mjs';
import { buildModel } from './build.mjs';
import { renderModel } from './render.mjs';

const PACK_3MF_PY = join(ROOT, 'tools', 'pack-ams-3mf.py');

function buildListingMarkdown(model, buildReport) {
  const p = model.print || {};
  const mw = model.makerworld || {};
  const tags = (mw.tags || []).map((t) => `\`${t}\``).join(' ');
  const filaments = Array.isArray(p.filament) ? p.filament.join(', ') : (p.filament || 'PLA / Silk PLA');

  const variantRows = buildReport.variants.map((v) => {
    const f = v.inspect?.features;
    const dimStr = (f?.bbox_min && f?.bbox_max)
      ? [0, 1, 2].map((i) => (f.bbox_max[i] - f.bbox_min[i]).toFixed(1)).join(' × ') + ' mm'
      : 'See STL';
    return `| **${v.label || v.id}** | \`${v.id}.stl\` / \`${v.id}.3mf\` | ${dimStr} |`;
  }).join('\n');

  return `# ${model.title || model.slug}

${model.summary || 'Parametric, support-free 3D printable design.'}

## Included Files / Variants

| Variant | Files | Dimensions (X × Y × Z) |
| :--- | :--- | :--- |
${variantRows}

## Recommended Print Settings

- **Nozzle:** ${p.nozzle || '0.4 mm'}
- **Layer Height:** ${p.layerHeight || '0.20 mm'}
- **Walls / Perimeters:** ${p.walls ?? 3}
- **Infill:** ${p.infill || '15% gyroid'}
- **Supports:** ${p.supports ? 'Yes (see notes)' : 'None (0°–45° support-free geometry)'}
- **Brim:** ${p.brim ? 'Recommended' : 'Not required (0.5 mm 45° bottom elephant-foot chamfer built in)'}
- **Suggested Filament:** ${filaments}

${model.notes ? `## Design & Assembly Notes\n\n${model.notes}\n` : ''}
## MakerWorld Upload Metadata

- **Category:** ${mw.category || 'Home & Decor'}
- **License:** ${mw.license || 'Standard Digital File License'}
- **Tags:** ${tags || '`3dprint` `parametric`'}
`;
}

export function packMakerWorld(slug, { size = 1024, openFinder = false } = {}) {
  const model = loadModel(slug);
  const buildReport = buildModel(slug);
  const renderReport = renderModel(slug, { size });

  const outRoot = join(DIST_DIR, slug);
  const mwDir = join(outRoot, 'makerworld');
  const mwFilesDir = join(mwDir, 'files');
  const mwPhotosDir = join(mwDir, 'photos');
  mkdirSync(mwFilesDir, { recursive: true });
  mkdirSync(mwPhotosDir, { recursive: true });

  const p = model.print || {};
  const layerHeight = String(p.layerHeight || '0.20').match(/[\d.]+/)?.[0] || '0.20';
  const nozzle = String(p.nozzle || '0.4').match(/[\d.]+/)?.[0] || '0.4';
  const walls = String(p.walls ?? 3);
  const infill = String(p.infill || '15%').match(/\d+%/)?.[0] || '15%';

  // Copy STLs and pack native millimeter Bambu Studio .3mf (single or multicolor AMS)
  const variantById = new Map((model.variants || []).map((mv) => [mv.id, mv]));
  for (const v of buildReport.variants) {
    copyFileSync(v.stl, join(mwFilesDir, basename(v.stl)));
    const out3mf = join(mwFilesDir, `${v.id}.3mf`);
    const cfgPath = join(outRoot, `${v.id}.3mf.json`);
    const parts = (v.amsParts && v.amsParts.length > 0)
      ? v.amsParts
      : [{ stl: v.stl, name: v.label || v.id, extruder: 1, color: model.filamentHex || '#B9D5E4' }];

    const vp = { ...p, ...(variantById.get(v.id)?.print || {}) };
    const vLayer = String(vp.layerHeight || layerHeight).match(/[\d.]+/)?.[0] || layerHeight;
    const vNozzle = String(vp.nozzle || nozzle).match(/[\d.]+/)?.[0] || nozzle;
    const vWalls = String(vp.walls ?? walls);
    const vInfill = String(vp.infill || infill).match(/\d+%/)?.[0] || infill;
    const vLineWidth = vp.lineWidth ? String(vp.lineWidth).match(/[\d.]+/)?.[0] : undefined;

    writeFileSync(cfgPath, JSON.stringify({
      obj_name: v.id,
      plate_name: v.label || v.id,
      title: `${model.title || slug} — ${v.label || v.id}`,
      desc: model.summary || '',
      layer_height: vLayer,
      nozzle: vNozzle,
      walls: vWalls,
      infill: vInfill,
      supports: Boolean(vp.supports),
      spiral_mode: Boolean(vp.spiralMode),
      line_width: vLineWidth,
      bottom_layers: vp.bottomLayers,
      top_layers: vp.topLayers,
      parts,
    }, null, 2));

    const r = spawnSync('python3', [PACK_3MF_PY, '--config', cfgPath, '-o', out3mf], {
      encoding: 'utf8',
      timeout: 120000,
    });
    if (r.status === 0) {
      console.log((r.stdout || '').trim());
    } else {
      throw new Error(`3MF pack failed for ${v.id}:\n${r.stderr || r.stdout}`);
    }
  }

  // Copy numbered photos in MakerWorld gallery order (01_cover.png first!)
  let photoIdx = 1;
  const pad = (n) => String(n).padStart(2, '0');
  const heroItem = renderReport.items.find((i) => i.id === renderReport.heroId) || renderReport.items[0];

  if (heroItem) {
    copyFileSync(heroItem.iso, join(mwPhotosDir, `${pad(photoIdx++)}_cover_${heroItem.id}.png`));
    copyFileSync(heroItem.quad, join(mwPhotosDir, `${pad(photoIdx++)}_views_${heroItem.id}.png`));
    for (const cw of heroItem.colorways || []) {
      copyFileSync(cw.iso, join(mwPhotosDir, `${pad(photoIdx++)}_colorway_${cw.palette}.png`));
    }
  }
  for (const item of renderReport.items) {
    if (heroItem && item.id === heroItem.id) continue;
    copyFileSync(item.iso, join(mwPhotosDir, `${pad(photoIdx++)}_variant_${item.id}.png`));
  }

  // Write MakerWorld copy-paste listing markdown
  const listingPath = join(mwDir, 'listing.md');
  writeFileSync(listingPath, buildListingMarkdown(model, buildReport));

  console.log(`\nREADY FOR MAKERWORLD: ${mwDir}`);
  console.log(`  - Listing copy : ${listingPath}`);
  console.log(`  - Model files  : ${mwFilesDir}`);
  console.log(`  - Studio photos: ${mwPhotosDir}`);

  if (openFinder && process.platform === 'darwin') {
    spawnSync('open', [mwDir]);
  }
  return { mwDir, listingPath };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  let slug = null;
  let size = 1024;
  let openFinder = false;
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--size' && args[i + 1]) size = Number(args[++i]) || 1024;
    else if (args[i] === '--open') openFinder = true;
    else if (!args[i].startsWith('-') && !slug) slug = args[i];
  }
  if (!slug) {
    console.error('Usage: npm run pack -- <slug> [--size 1024] [--open]');
    process.exit(1);
  }
  packMakerWorld(slug, { size, openFinder });
}
