import {bundle} from '@remotion/bundler';
import {fileURLToPath} from 'node:url';
import {resolve} from 'node:path';
import {copyFileSync} from 'node:fs';

const outDir = resolve(process.argv[2] ?? 'subtitle-bundle');
await bundle({
  entryPoint: fileURLToPath(new URL('./index.jsx', import.meta.url)),
  outDir,
  publicDir: resolve('visual/assets'),
  webpackOverride: config => ({
    ...config,
    resolve: {...config.resolve, alias: {...config.resolve.alias,
      '@rive-app/canvas-advanced$': resolve('visual/rive-runtime.mjs')}},
  }),
});
copyFileSync(resolve('node_modules/@rive-app/canvas-advanced/rive.wasm'),resolve(outDir,'public/rive.wasm'));
