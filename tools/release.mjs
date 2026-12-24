#!/usr/bin/env node
/**
 * Publish a packaged MakerWorld bundle (dist/<slug>/makerworld/*) as a versioned
 * GitHub Release via `gh release create`, keeping large binaries out of git history.
 *
 * Usage:
 *   npm run release -- starter-coaster v1.0.0
 */
import { spawnSync } from 'node:child_process';
import { existsSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { DIST_DIR, ROOT } from './config.mjs';

const [slug, version] = process.argv.slice(2);
if (!slug || !version) {
  console.error('Usage: npm run release -- <slug> <version>  (e.g. starter-coaster v1.0.0)');
  process.exit(1);
}

const mwDir = join(DIST_DIR, slug, 'makerworld');
const filesDir = join(mwDir, 'files');
const photosDir = join(mwDir, 'photos');
const listingPath = join(mwDir, 'listing.md');

if (!existsSync(listingPath)) {
  console.error(`MakerWorld pack not found at ${mwDir}. Run \`npm run pack -- ${slug}\` first.`);
  process.exit(1);
}

const assets = [];
for (const dir of [filesDir, photosDir]) {
  if (!existsSync(dir)) continue;
  for (const f of readdirSync(dir)) {
    if (!f.startsWith('.')) assets.push(join(dir, f));
  }
}

const tag = `${slug}-${version}`;
const args = ['release', 'create', tag, ...assets, '--title', `${slug} ${version}`, '--notes-file', listingPath];
console.log(`Creating GitHub Release ${tag} with ${assets.length} assets...`);
const r = spawnSync('gh', args, { cwd: ROOT, stdio: 'inherit' });
process.exit(r.status ?? 1);
