#!/usr/bin/env node
/**
 * Generate the CAD Studio gallery at dist/gallery/:
 *   - manifest.json  (consumed by OpenRSCAD Local's Gallery & Projects dropdown)
 *   - index.html     (local visual browser grouped by project folder)
 *   - catalog.json   (project-level summary metadata)
 *
 * Usage:
 *   npm run gallery              # incremental build (new/changed .scad only)
 *   npm run gallery -- --force   # re-render every .scad
 *   npm run gallery -- --check   # exit 1 if manifest is stale
 *   npm run gallery -- --open    # open dist/gallery/index.html after building
 */
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import {
  existsSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import { homedir } from 'node:os';
import { basename, dirname, join, relative } from 'node:path';
import {
  DIST_DIR,
  MODELS_DIR,
  ROOT,
  getOpenScadEnv,
  listModelSlugs,
  loadModel,
  resolveOpenRSCAD,
} from './config.mjs';

const args = new Set(process.argv.slice(2));
const force = args.has('--force');
const check = args.has('--check');
const openBrowser = args.has('--open');

const galleryDir = join(DIST_DIR, 'gallery');
const manifestPath = join(galleryDir, 'manifest.json');
const bin = resolveOpenRSCAD();
const env = getOpenScadEnv();

if (!bin) {
  console.error('openrscad CLI not found (set OPENRSCAD_BIN or run npm run doctor)');
  process.exit(2);
}

function walkScad(dir) {
  const results = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith('.')) continue;
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === 'assets' || entry.name === 'spec') continue;
      results.push(...walkScad(full));
    } else if (entry.name.endsWith('.scad')) {
      results.push(full);
    }
  }
  return results;
}

// Seed original creation dates from legacy PluginManagementScad manifest if present
// so "newest first" chronological grouping in OpenRSCAD Local stays meaningful.
const legacyDates = new Map();
const legacyManifest = join(homedir(), 'dev', 'PluginManagementScad', 'output', 'gallery', 'manifest.json');
if (existsSync(legacyManifest)) {
  try {
    const legacy = JSON.parse(readFileSync(legacyManifest, 'utf8'));
    for (const e of legacy.entries || []) {
      if (e.id && e.created) {
        legacyDates.set(e.id, { iso: e.created, source: e.createdSource || 'legacy' });
        const stem = e.source ? basename(e.source, '.scad') : e.id;
        if (!legacyDates.has(stem)) {
          legacyDates.set(stem, { iso: e.created, source: e.createdSource || 'legacy' });
        }
      }
    }
  } catch { /* ignore */ }
}

function createdAt(file) {
  const stem = basename(file, '.scad');
  if (legacyDates.has(stem)) return legacyDates.get(stem);
  try {
    const out = execFileSync(
      'git',
      ['log', '--diff-filter=A', '--follow', '--format=%aI', '--', file],
      { cwd: ROOT, encoding: 'utf8' },
    )
      .trim()
      .split('\n')
      .filter(Boolean);
    if (out.length) return { iso: out[out.length - 1], source: 'git' };
  } catch { /* fall through */ }
  return { iso: statSync(file).birthtime.toISOString(), source: 'fs' };
}

function sha(files) {
  const h = createHash('sha256');
  for (const f of [...files].sort()) {
    if (existsSync(f)) h.update(f).update(readFileSync(f));
  }
  return h.digest('hex').slice(0, 16);
}

const prev = existsSync(manifestPath)
  ? JSON.parse(readFileSync(manifestPath, 'utf8'))
  : { entries: [] };
const prevById = new Map((prev.entries || []).map((e) => [e.id, e]));

const sources = walkScad(MODELS_DIR).sort();
const activeIds = new Set();
const entries = [];
let stale = 0;

for (const file of sources) {
  const relFromModels = relative(MODELS_DIR, file);
  const id = relFromModels.replace(/\.scad$/, '').replaceAll('/', '__');
  activeIds.add(id);

  const entryDir = join(galleryDir, id);
  const stl = join(entryDir, `${id}.stl`);
  const png = join(entryDir, `${id}.png`);
  const sum = join(entryDir, 'summary.json');
  const dep = join(entryDir, 'deps.d');

  const old = prevById.get(id);
  const created = old?.created
    ? { iso: old.created, source: old.createdSource || 'manifest' }
    : createdAt(file);

  const prevDeps = old?.deps ?? [];
  const currentHash = sha([file, ...prevDeps]);
  const fresh =
    !force &&
    old &&
    old.hash === currentHash &&
    (old.status !== 'ok' || ([stl, sum].every(existsSync) && (!old.png || existsSync(png))));

  if (fresh) {
    entries.push(old);
    continue;
  }

  stale++;
  if (check) {
    console.error(`stale: ${relFromModels}`);
    continue;
  }

  mkdirSync(entryDir, { recursive: true });
  const cwd = dirname(file);
  const run = (cliArgs) =>
    spawnSync(bin, [file, ...cliArgs], { cwd, env, encoding: 'utf8', timeout: 180_000 });

  const r = run(['-o', stl, '--summary-file', sum, '-d', dep]);
  const status = r.status === 0 ? 'ok' : 'error';
  const error =
    status === 'ok'
      ? undefined
      : (r.stderr || '').split('\n').filter(Boolean).slice(0, 3).join(' | ');

  let pngError;
  if (status === 'ok') {
    const pr = run([
      '-o',
      png,
      '--imgsize',
      '800,600',
      '--autocenter',
      '--viewall',
      '--colorscheme',
      'Tomorrow Night',
    ]);
    if (pr.status !== 0) {
      pngError = (pr.stderr || '').split('\n').filter(Boolean).slice(-1)[0];
    }
  }

  let depFiles = [];
  if (existsSync(dep)) {
    depFiles = readFileSync(dep, 'utf8')
      .replace(/\\\n/g, ' ')
      .split(':')
      .slice(1)
      .join(':')
      .split(/\s+/)
      .filter(Boolean)
      .filter((f) => f !== file && f !== stl);
    rmSync(dep);
  }

  let summary = null;
  try {
    summary = JSON.parse(readFileSync(sum, 'utf8'));
  } catch { /* none */ }

  entries.push({
    id,
    source: relative(ROOT, file),
    status,
    error,
    created: created.iso,
    createdSource: created.source,
    hash: sha([file, ...depFiles]),
    deps: depFiles,
    stl: status === 'ok' ? relative(ROOT, stl) : null,
    png: status === 'ok' && existsSync(png) ? relative(ROOT, png) : null,
    pngError,
    summary,
  });

  console.log(`${status === 'ok' ? 'ok  ' : 'FAIL'} ${relFromModels}${error ? '  ' + error : ''}`);
}

// Prune removed entries
for (const id of prevById.keys()) {
  if (!activeIds.has(id)) {
    stale++;
    if (!check) rmSync(join(galleryDir, id), { recursive: true, force: true });
  }
}

if (check) {
  if (stale) {
    console.error(`${stale} stale gallery entr${stale === 1 ? 'y' : 'ies'}. Run: npm run gallery`);
    process.exit(1);
  }
  console.log('gallery up to date');
  process.exit(0);
}

entries.sort((a, b) => b.created.localeCompare(a.created) || a.id.localeCompare(b.id));
mkdirSync(galleryDir, { recursive: true });
writeFileSync(
  manifestPath,
  JSON.stringify(
    {
      generated: new Date().toISOString(),
      engine: basename(bin),
      count: entries.length,
      entries,
    },
    null,
    2,
  ) + '\n',
);

// Build project-level catalog + static HTML browser
const entryBySlug = new Map();
for (const e of entries) {
  const slug = e.source.split('/')[1];
  if (!entryBySlug.has(slug)) entryBySlug.set(slug, []);
  entryBySlug.get(slug).push(e);
}

const slugs = listModelSlugs();
const cards = [];
for (const slug of slugs) {
  let model;
  try {
    model = loadModel(slug);
  } catch {
    continue;
  }
  const distSlug = join(DIST_DIR, slug);
  const renderJsonPath = join(distSlug, 'render.json');
  const buildJsonPath = join(distSlug, 'build.json');
  const mwDir = join(distSlug, 'makerworld');

  let coverRel = null;
  let variantCount = (model.variants || []).length || 1;
  let builtAt = null;

  if (existsSync(renderJsonPath)) {
    try {
      const r = JSON.parse(readFileSync(renderJsonPath, 'utf8'));
      const hero = r.items?.find((i) => i.id === r.heroId) || r.items?.[0];
      if (hero?.iso && existsSync(hero.iso)) {
        coverRel = relative(galleryDir, hero.iso);
      }
    } catch { /* ignore */ }
  }
  if (!coverRel) {
    const firstWithPng = (entryBySlug.get(slug) || []).find((e) => e.png && existsSync(join(ROOT, e.png)));
    if (firstWithPng) coverRel = relative(galleryDir, join(ROOT, firstWithPng.png));
  }
  if (existsSync(buildJsonPath)) {
    try {
      const b = JSON.parse(readFileSync(buildJsonPath, 'utf8'));
      builtAt = b.builtAt;
      variantCount = b.variants?.length || variantCount;
    } catch { /* ignore */ }
  }

  cards.push({
    slug,
    title: model.title || slug,
    engine: model.engine || 'openrscad',
    hasManifest: model.hasManifest,
    hasMakerWorldPack: existsSync(join(mwDir, 'listing.md')),
    coverRel,
    variantCount,
    scadCount: (entryBySlug.get(slug) || []).length,
    builtAt,
    sourceDir: model.dir,
    mwDir,
  });
}

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>CAD Studio Gallery</title>
<style>
  :root { --bg:#0d1016; --card:#161b24; --border:#252d3b; --text:#e8edf5; --muted:#8f9bb3; --accent:#64b5f6; --ok:#4caf50; }
  * { box-sizing:border-box; }
  body { margin:0; font:14px/1.45 -apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); padding:28px; }
  header { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:24px; border-bottom:1px solid var(--border); padding-bottom:16px; }
  h1 { margin:0; font-size:22px; }
  .meta { color:var(--muted); font-size:13px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(290px,1fr)); gap:18px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; overflow:hidden; display:flex; flex-direction:column; }
  .thumb { aspect-ratio:4/3; background:#090c11; display:flex; align-items:center; justify-content:center; color:var(--muted); font-size:12px; }
  .thumb img { width:100%; height:100%; object-fit:cover; }
  .body { padding:14px; display:flex; flex-direction:column; gap:8px; }
  .title { font-weight:600; font-size:15px; }
  .badges { display:flex; flex-wrap:wrap; gap:6px; }
  .badge { font-size:11px; padding:2px 8px; border-radius:999px; background:#202736; color:var(--muted); }
  .badge.ok { background:rgba(76,175,80,.18); color:#81c784; }
  .cmd { font:11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace; background:#0b0e14; padding:6px 8px; border-radius:6px; color:#b8c7e0; overflow-x:auto; white-space:nowrap; }
</style>
</head>
<body>
<header>
  <h1>CAD Studio Gallery</h1>
  <div class="meta">${cards.length} collections · ${entries.length} .scad files · generated ${new Date().toLocaleString()}</div>
</header>
<div class="grid">
${cards
  .map(
    (c) => `  <div class="card">
    <div class="thumb">${c.coverRel ? `<img src="${c.coverRel}" alt="${c.title}" loading="lazy" />` : 'Not rendered yet'}</div>
    <div class="body">
      <div class="title">${c.title}</div>
      <div class="badges">
        <span class="badge">${c.engine}</span>
        <span class="badge">${c.scadCount || c.variantCount} model${(c.scadCount || c.variantCount) === 1 ? '' : 's'}</span>
        ${c.hasManifest ? '<span class="badge ok">model.json</span>' : ''}
        ${c.hasMakerWorldPack ? '<span class="badge ok">MakerWorld ready</span>' : ''}
      </div>
      <div class="cmd">npm run pack -- ${c.slug}</div>
    </div>
  </div>`,
  )
  .join('\n')}
</div>
</body>
</html>`;

const outHtml = join(galleryDir, 'index.html');
writeFileSync(outHtml, html);
writeFileSync(
  join(galleryDir, 'catalog.json'),
  JSON.stringify({ generatedAt: new Date().toISOString(), projects: cards }, null, 2) + '\n',
);
console.log(
  `GALLERY UPDATED: ${relative(ROOT, manifestPath)} (${entries.length} .scad, ${stale} rebuilt) + ${relative(ROOT, outHtml)}`,
);

if (openBrowser) {
  spawnSync('open', [outHtml]);
}
