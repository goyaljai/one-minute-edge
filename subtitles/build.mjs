import {bundle} from '@remotion/bundler';
import {fileURLToPath} from 'node:url';
import {resolve} from 'node:path';

await bundle({
  entryPoint: fileURLToPath(new URL('./index.jsx', import.meta.url)),
  outDir: resolve(process.argv[2] ?? 'subtitle-bundle'),
  publicDir: null,
});
