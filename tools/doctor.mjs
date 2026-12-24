#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolveOpenRSCAD, resolveSculta, getOpenScadEnv, listModelSlugs } from './config.mjs';

const openrscad = resolveOpenRSCAD();
const sculta = resolveSculta();
const env = getOpenScadEnv();

function check(label, ok, detail) {
  console.log(`${ok ? 'OK  ' : 'MISS'} ${label.padEnd(18)} ${detail}`);
}

check('openrscad CLI', Boolean(openrscad), openrscad || 'Set OPENRSCAD_BIN in .env');
check('OpenRSCAD App', existsSync('/Applications/OpenRSCAD Local.app'), '/Applications/OpenRSCAD Local.app');
check('sculta CLI', Boolean(sculta), sculta ? spawnSync(sculta, ['--version'], { encoding: 'utf8' }).stdout.trim() : 'Install sculta');
check('BambuStudio App', existsSync('/Applications/BambuStudio.app'), '/Applications/BambuStudio.app');

const py = spawnSync('python3', ['--version'], { encoding: 'utf8' });
check('python3', py.status === 0, py.stdout.trim() || py.stderr.trim());

const gh = spawnSync('gh', ['auth', 'status'], { encoding: 'utf8' });
check('gh CLI auth', gh.status === 0, gh.status === 0 ? 'authenticated' : 'run `gh auth login`');

check('OPENSCADPATH', Boolean(env.OPENSCADPATH), env.OPENSCADPATH);
check('models/', true, `${listModelSlugs().length} project folders`);
