// Build once for static hosting. Runtime workers import the unbundled research tools.
import { build } from 'esbuild';
import { readFileSync, writeFileSync, readdirSync } from 'node:fs';
import { resolve, join } from 'node:path';

const result = await build({
  entryPoints: ['desk.mjs'],
  bundle: true,
  format: 'esm',
  platform: 'browser',
  target: 'es2022',
  outfile: 'workspace.js',
  metafile: true,
  minify: true,
  legalComments: 'eof',
  external: ['node:worker_threads'],
  banner: {
    js: '/*! Crew Lab · Includes LangGraph.js (c) 2024 LangChain, MIT. See NOTICE.txt for licenses. */',
  },
});
const used = new Set();
for (const [path, meta] of Object.entries(result.metafile.outputs['workspace.js'].inputs)) {
  if (!meta.bytesInOutput || !path.startsWith('node_modules/')) continue;
  const parts = path.split('/');
  const index = parts.lastIndexOf('node_modules');
  used.add(parts.slice(0, index + (parts[index + 1].startsWith('@') ? 3 : 2)).join('/'));
}

// These two MIT packages omit their root license text from the registry tarball.
// Notices verified against the original upstream repositories.
const upstream = {
  '@cfworker/json-schema': '2020 Jeremy Danyow',
  'js-tiktoken': '2022 OpenAI, Shantanu Jain',
};
const mit = readFileSync('node_modules/@langchain/langgraph/LICENSE', 'utf8');
const notices = [
  'Crew Lab · Third-party licenses\n\nLangGraph.js source: https://github.com/langchain-ai/langgraphjs/tree/bb9e12c706d215198d4d77c400da400bc737f8e7',
];
for (const dir of [...used].sort()) {
  const pkg = JSON.parse(readFileSync(join(dir, 'package.json'), 'utf8'));
  const file = readdirSync(dir).find((s) => /^license(\.(md|txt))?$/i.test(s));
  let contents;
  if (file) contents = readFileSync(resolve(dir, file), 'utf8').trim();
  else if (upstream[pkg.name] && pkg.license === 'MIT')
    contents = mit.replace('2024 LangChain', upstream[pkg.name]).trim();
  else throw Error('Missing license: ' + pkg.name);
  notices.push(
    pkg.name + ' ' + pkg.version + '\n' + (pkg.repository?.url || pkg.repository || '') + '\n\n' + contents,
  );
}
notices.push(
  'neoqs (vendored by langsmith/internal/qs)\n\n' +
    readFileSync('node_modules/langsmith/internal/qs/LICENSE.md', 'utf8').trim(),
);
notices.push(
  'tslib helpers (vendored by langsmith)\nhttps://github.com/microsoft/tslib/blob/main/LICENSE.txt\n\n' +
    'Copyright (c) Microsoft Corporation.\n\n' +
    'Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted.\n\n' +
    'THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.',
);
writeFileSync('NOTICE.txt', notices.join('\n\n' + '-'.repeat(68) + '\n\n') + '\n');
console.log(
  'workspace.js, ' +
    result.metafile.outputs['workspace.js'].bytes +
    ' bytes, ' +
    used.size +
    ' bundled dependency notices.',
);
