#!/usr/bin/env node
/**
 * Render studio PNGs (iso cover, 4-view quad, optional colorways), SVG blueprint,
 * and GLB preview for a built model using the Sculta CLI.
 *
 * Usage:
 *   npm run render -- starter-coaster
 *   npm run render -- starter-coaster --size 1280 --mat rose
 */
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { DIST_DIR, PALETTES, loadModel, resolveSculta } from './config.mjs';

function runSculta(sculta, args, stdin) {
  const r = spawnSync(sculta, args, { input: stdin, encoding: 'utf8', timeout: 120000 });
  if (r.status !== 0) {
    throw new Error(`sculta failed (${args.join(' ')}):\n${r.stderr || r.stdout}`);
  }
  return r.stdout;
}

export function renderModel(slug, { size = 1024, matOverride = null, heroOnly = false, includeGlb = false } = {}) {
  const sculta = resolveSculta();
  if (!sculta) throw new Error('sculta CLI not found');

  const model = loadModel(slug);
  const outRoot = join(DIST_DIR, slug);
  const stlDir = join(outRoot, 'stl');
  const mediaDir = join(outRoot, 'media');
  mkdirSync(mediaDir, { recursive: true });

  if (!existsSync(stlDir)) {
    throw new Error(`No built STLs in dist/${slug}/stl/. Run \`npm run build -- ${slug}\` first.`);
  }

  const stls = readdirSync(stlDir).filter((f) => f.endsWith('.stl')).sort();
  if (stls.length === 0) throw new Error(`No .stl files found in ${stlDir}`);

  const heroId = model.heroVariant || stls[0].replace(/\.stl$/, '');
  const primaryPaletteKey = matOverride || model.palette || 'clay';
  const primaryMat = PALETTES[primaryPaletteKey] || PALETTES.clay;
  const extraColorways = (model.colorways || []).filter((c) => c !== primaryPaletteKey && PALETTES[c]);

  const rendered = [];

  for (const file of stls) {
    const id = file.replace(/\.stl$/, '');
    if (heroOnly && id !== heroId) continue;

    const stlAbs = join(stlDir, file);
    const script = `units("mm")\np = load("${stlAbs}") | mat("${primaryMat.name}", color=${primaryMat.color}, metallic=${primaryMat.metallic}, roughness=${primaryMat.roughness}) | smooth(35)\n`;

    const isoPng = join(mediaDir, `${id}_iso.png`);
    const quadPng = join(mediaDir, `${id}_quad.png`);
    const svgOut = join(mediaDir, `${id}_blueprint.svg`);
    const glbOut = join(mediaDir, `${id}.glb`);

    runSculta(sculta, ['render', '--no-strict', '--allow-import-dir', stlDir, '--unit', 'mm', '--size', String(size), '--view', 'iso', '--out', isoPng, '-'], script);
    runSculta(sculta, ['eval', '--no-strict', '--allow-import-dir', stlDir, '--unit', 'mm', '--size', String(size), '--view', 'quad', '--render', quadPng, '-'], script);

    const entry = { id, iso: isoPng, quad: quadPng, colorways: [] };

    if (id === heroId) {
      const evalArgs = ['eval', '--no-strict', '--allow-import-dir', stlDir, '--unit', 'mm', '--draw', svgOut];
      if (includeGlb) evalArgs.push('--out', glbOut);
      evalArgs.push('-');
      runSculta(sculta, evalArgs, script);
      entry.blueprint = svgOut;
      if (includeGlb) entry.glb = glbOut;

      for (const cw of extraColorways) {
        const m = PALETTES[cw];
        const cwScript = `units("mm")\np = load("${stlAbs}") | mat("${m.name}", color=${m.color}, metallic=${m.metallic}, roughness=${m.roughness}) | smooth(35)\n`;
        const cwPng = join(mediaDir, `${id}_${cw}_iso.png`);
        runSculta(sculta, ['render', '--no-strict', '--allow-import-dir', stlDir, '--unit', 'mm', '--size', String(size), '--view', 'iso', '--out', cwPng, '-'], cwScript);
        entry.colorways.push({ palette: cw, iso: cwPng });
      }
    }

    console.log(`RENDERED ${slug}/${id} (${primaryPaletteKey}, ${size}px)`);
    rendered.push(entry);
  }

  const report = {
    slug,
    heroId,
    palette: primaryPaletteKey,
    renderedAt: new Date().toISOString(),
    items: rendered,
  };
  writeFileSync(join(outRoot, 'render.json'), JSON.stringify(report, null, 2));
  return report;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  let slug = null;
  let size = 1024;
  let matOverride = null;
  let heroOnly = false;
  let includeGlb = false;
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--size' && args[i + 1]) size = Number(args[++i]) || 1024;
    else if (args[i] === '--mat' && args[i + 1]) matOverride = args[++i];
    else if (args[i] === '--hero-only') heroOnly = true;
    else if (args[i] === '--glb') includeGlb = true;
    else if (!args[i].startsWith('-') && !slug) slug = args[i];
  }
  if (!slug) {
    console.error('Usage: npm run render -- <slug> [--size 1024] [--mat frost] [--hero-only] [--glb]');
    process.exit(1);
  }
  renderModel(slug, { size, matOverride, heroOnly, includeGlb });
}
