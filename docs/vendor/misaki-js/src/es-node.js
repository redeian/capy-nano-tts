import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { createRequire } from 'node:module';
import { createSpanishG2P } from './es.js';

export * from './es.js';

export async function fromDir(directory) {
  let path;
  if (directory === undefined) {
    try { path = createRequire(import.meta.url).resolve('misaki-js-es-data/model'); }
    catch (error) {
      if (error.code !== 'MODULE_NOT_FOUND') throw error;
      throw new Error('Install misaki-js-es-data or pass a model directory to fromDir()', { cause: error });
    }
  } else path = join(directory, 'es-protophone.bin');
  return createSpanishG2P(await readFile(path));
}
