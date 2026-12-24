#!/usr/bin/env node
/**
 * Compile a model (OpenRSCAD .scad or Sculta .sculta) to STL(s) in dist/<slug>/stl/
 * with manifold verification and summary metadata.
 *
 * Usage:
 *   npm run build -- starter-coaster
 *   npm run build -- starter-coaster --variant standard
 */
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { DIST_DIR, getOpenScadEnv, loadModel, resolveOpenRSCAD, resolveSculta } from './config.mjs';

function formatScadParam(k, v) {
  if (typeof v === 'string') return `${k}=${JSON.stringify(v)}`;
  if (typeof v === 'boolean') return `${k}=${v ? 'true' : 'false'}`;
  return `${k}=${v}`;
}

export function buildModel(slug, { variantFilter = null, strict = false } = {}) {
  const model = loadModel(slug);
  const outRoot = join(DIST_DIR, slug);
  const stlDir = join(outRoot, 'stl');
  mkdirSync(stlDir, { recursive: true });

  const variants = (model.variants && model.variants.length > 0)
    ? model.variants
    : [{ id: slug, entry: model.entry, params: {} }];

  const selected = variantFilter
    ? variants.filter((v) => v.id === variantFilter)
    : variants;

  if (selected.length === 0) {
    throw new Error(`Variant "${variantFilter}" not found in models/${slug}`);
  }

  const openrscad = resolveOpenRSCAD();
  const sculta = resolveSculta();
  const env = getOpenScadEnv();
  const results = [];

  for (const v of selected) {
    const entryFile = v.entry || model.entry;
    const absEntry = join(model.dir, entryFile);
    if (!existsSync(absEntry)) {
      throw new Error(`Entry file not found: ${absEntry}`);
    }
    const isSculta = entryFile.endsWith('.sculta') || model.engine === 'sculta';
    const stlOut = join(stlDir, `${v.id}.stl`);
    const sumOut = join(stlDir, `${v.id}.summary.json`);
    const t0 = Date.now();

    if (isSculta) {
      if (!sculta) throw new Error('sculta CLI not found');
      const args = ['eval', '--strict', '--critique', '--profile', 'print', '--unit', 'mm', '--out', stlOut, absEntry];
      const r = spawnSync(sculta, args, { cwd: model.dir, encoding: 'utf8', timeout: 180000 });
      if (r.status !== 0) {
        throw new Error(`sculta build failed for ${v.id}:\n${r.stderr || r.stdout}`);
      }
    } else {
      if (!openrscad) throw new Error('openrscad CLI not found (set OPENRSCAD_BIN)');
      const args = [absEntry, '-o', stlOut, '--summary-file', sumOut];
      for (const [k, val] of Object.entries(v.params || {})) {
        args.push('-D', formatScadParam(k, val));
      }
      const r = spawnSync(openrscad, args, { cwd: model.dir, env, encoding: 'utf8', timeout: 180000 });
      const combined = `${r.stdout || ''}\n${r.stderr || ''}`;
      const hasNotManifold = combined.includes('NotManifold');
      if (r.status !== 0 || (strict && hasNotManifold)) {
        throw new Error(`openrscad build failed for ${v.id}:\n${combined}`);
      }
      if (hasNotManifold) {
        console.warn(`WARN  ${slug}/${v.id}: OpenRSCAD reported NotManifold warning (pass --strict to fail)`);
      }
    }

    let inspect = null;
    if (sculta && existsSync(stlOut)) {
      const ir = spawnSync(sculta, ['inspect', '--unit', 'mm', '--json', stlOut], { encoding: 'utf8', timeout: 60000 });
      if (ir.status === 0) {
        try { inspect = JSON.parse(ir.stdout); } catch { /* ignore */ }
      }
    }

    let summary = null;
    if (existsSync(sumOut)) {
      try { summary = JSON.parse(readFileSync(sumOut, 'utf8')); } catch { /* ignore */ }
    }

    const ms = Date.now() - t0;
    const bbox = inspect?.bbox_mm || inspect?.size_mm || null;
    console.log(`BUILT ${slug}/${v.id}.stl (${ms} ms)${bbox ? ` bbox=${JSON.stringify(bbox)}` : ''}`);

    // Optional multicolor AMS sub-parts (compiled individually for pack-ams-3mf.py)
    const amsParts = [];
    if (Array.isArray(v.parts) && v.parts.length > 0 && !isSculta) {
      const partDir = join(stlDir, v.id);
      mkdirSync(partDir, { recursive: true });
      for (const part of v.parts) {
        const partStl = join(partDir, `${part.id}.stl`);
        const mergedParams = { ...(v.params || {}), ...(part.params || {}) };
        const pArgs = [absEntry, '-o', partStl];
        for (const [k, val] of Object.entries(mergedParams)) {
          pArgs.push('-D', formatScadParam(k, val));
        }
        const pr = spawnSync(openrscad, pArgs, { cwd: model.dir, env, encoding: 'utf8', timeout: 180000 });
        if (pr.status !== 0) {
          throw new Error(`openrscad AMS part build failed for ${v.id}/${part.id}:\n${pr.stderr || pr.stdout}`);
        }
        amsParts.push({
          id: part.id,
          name: part.name || part.id,
          extruder: part.extruder ?? (amsParts.length + 1),
          color: part.color || '#CCCCCC',
          stl: partStl,
        });
      }
      console.log(`BUILT ${slug}/${v.id} AMS parts (${amsParts.length} colors)`);
    }

    results.push({ id: v.id, label: v.label || v.id, stl: stlOut, amsParts, ms, inspect, summary, params: v.params || {} });
  }

  const buildReport = {
    slug,
    title: model.title || slug,
    builtAt: new Date().toISOString(),
    variants: results,
  };
  writeFileSync(join(outRoot, 'build.json'), JSON.stringify(buildReport, null, 2));
  return buildReport;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  let slug = null;
  let variantFilter = null;
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--variant' && args[i + 1]) variantFilter = args[++i];
    else if (!args[i].startsWith('-') && !slug) slug = args[i];
  }
  if (!slug) {
    console.error('Usage: npm run build -- <slug> [--variant <id>]');
    process.exit(1);
  }
  buildModel(slug, { variantFilter });
}
