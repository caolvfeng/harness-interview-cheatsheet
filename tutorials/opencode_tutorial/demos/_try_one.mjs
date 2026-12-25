import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const file = process.argv[2];
const mod = await import(pathToFileURL(resolve(file)).href);
try {
  const out = await mod.run();
  console.log(JSON.stringify(out, null, 2));
} catch (e) {
  console.error('FAILED', e.stack);
  process.exitCode = 1;
}