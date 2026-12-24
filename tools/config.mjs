import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

export const ROOT = resolve(new URL('..', import.meta.url).pathname);
export const MODELS_DIR = join(ROOT, 'models');
export const LIBS_DIR = join(ROOT, 'libs');
export const DIST_DIR = join(ROOT, 'dist');

// Load optional .env without external dependencies
const envPath = join(ROOT, '.env');
if (existsSync(envPath)) {
  for (const line of readFileSync(envPath, 'utf8').split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eq = trimmed.indexOf('=');
    if (eq > 0) {
      const k = trimmed.slice(0, eq).trim();
      const v = trimmed.slice(eq + 1).trim().replace(/^["']|["']$/g, '');
      if (!process.env[k]) process.env[k] = v;
    }
  }
}

function which(cmd) {
  const r = spawnSync('which', [cmd], { encoding: 'utf8' });
  return r.status === 0 ? r.stdout.trim() : null;
}

export function resolveOpenRSCAD() {
  const candidates = [
    process.env.OPENRSCAD_BIN,
    resolve(ROOT, '..', 'openrscad', 'target', 'release', 'openrscad'),
    join(homedir(), 'dev', 'openrscad', 'target', 'release', 'openrscad'),
    which('openrscad'),
  ].filter(Boolean);
  for (const p of candidates) {
    if (existsSync(p)) return p;
  }
  return null;
}

export function resolveSculta() {
  const candidates = [
    process.env.SCULTA_BIN,
    join(homedir(), '.local', 'bin', 'sculta'),
    which('sculta'),
  ].filter(Boolean);
  for (const p of candidates) {
    if (existsSync(p)) return p;
  }
  return null;
}

export function getOpenScadEnv() {
  const userLibs = process.env.OPENSCADPATH || join(homedir(), 'Documents', 'OpenSCAD', 'libraries');
  const paths = [LIBS_DIR, userLibs].filter((p) => existsSync(p));
  return {
    ...process.env,
    OPENSCADPATH: paths.join(':'),
  };
}

export const PALETTES = {
  frost:     { name: 'frost_silk',     color: '(0.73, 0.87, 0.92)', metallic: 0.16, roughness: 0.28 },
  rose:      { name: 'rose_silk',      color: '(0.91, 0.72, 0.78)', metallic: 0.16, roughness: 0.28 },
  berry:     { name: 'berry_silk',     color: '(0.82, 0.42, 0.60)', metallic: 0.18, roughness: 0.26 },
  champagne: { name: 'champagne_silk', color: '(0.90, 0.82, 0.68)', metallic: 0.22, roughness: 0.25 },
  mint:      { name: 'mint_silk',      color: '(0.75, 0.89, 0.84)', metallic: 0.16, roughness: 0.28 },
  clay:      { name: 'studio_clay',    color: '(0.82, 0.78, 0.74)', metallic: 0.10, roughness: 0.36 },
  obsidian:  { name: 'matte_obsidian', color: '(0.16, 0.17, 0.19)', metallic: 0.08, roughness: 0.45 },
  emerald:   { name: 'emerald_silk',   color: '(0.18, 0.56, 0.38)', metallic: 0.18, roughness: 0.28 },
  crimson:   { name: 'crimson_silk',   color: '(0.78, 0.22, 0.24)', metallic: 0.16, roughness: 0.28 },
};

/**
 * Resolve a model slug to its directory + manifest (or auto-discovered .scad/.sculta entry).
 */
export function loadModel(slug) {
  const dir = join(MODELS_DIR, slug);
  if (!existsSync(dir)) {
    throw new Error(`Model folder not found: models/${slug}`);
  }
  const manifestPath = join(dir, 'model.json');
  if (existsSync(manifestPath)) {
    const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
    return {
      slug,
      dir,
      manifestPath,
      hasManifest: true,
      ...manifest,
    };
  }
  // Auto-discover primary .scad or .sculta file if no model.json exists yet
  const files = readdirSync(dir).filter((f) => f.endsWith('.scad') || f.endsWith('.sculta')).sort();
  if (files.length === 0) {
    throw new Error(`No .scad or .sculta files found in models/${slug}`);
  }
  const entry = files[0];
  return {
    slug,
    dir,
    manifestPath: null,
    hasManifest: false,
    title: slug.replace(/[-_]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
    engine: entry.endsWith('.sculta') ? 'sculta' : 'openrscad',
    entry,
    palette: 'clay',
    variants: files.map((f) => ({
      id: f.replace(/\.(scad|sculta)$/, ''),
      entry: f,
      params: {},
    })),
  };
}

export function listModelSlugs() {
  if (!existsSync(MODELS_DIR)) return [];
  return readdirSync(MODELS_DIR, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('.'))
    .map((d) => d.name)
    .sort();
}
