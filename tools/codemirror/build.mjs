// Builds the CodeMirror 6 bundle of the take page once (VC-185). The bundle is in git; run this only to change it.
//   cd tools/codemirror && npm ci && node build.mjs
// VERSION is in the URL (/runtime/codemirror/<VERSION>/codemirror.mjs), so a browser can cache the file for
// one year. Keep it equal to program_code.CODEMIRROR_VERSION, and change both when the bundle changes.
import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const VERSION = '6.44.3-1';
const here = path.dirname(fileURLToPath(import.meta.url));

await build({
  entryPoints: [path.join(here, 'entry.mjs')],
  outfile: path.join(here, '..', '..', 'static', 'js', 'vendor', 'codemirror', VERSION, 'codemirror.mjs'),
  bundle: true,
  format: 'esm',
  minify: true,
  target: 'es2020',
  legalComments: 'eof',
});
console.log(`built static/js/vendor/codemirror/${VERSION}/codemirror.mjs`);
