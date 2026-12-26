// Node.js entry point: the same API plus loading data files from disk (by default the package's own data/).
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createEnglishG2P } from './index.js';

export * from './index.js';

export const DATA_DIR = fileURLToPath(new URL('../data/', import.meta.url));

/** @param {string} [dir] — directory with the data files */
export function fromDir(dir = DATA_DIR) {
  return createEnglishG2P({
    json: async (name) => JSON.parse(await readFile(join(dir, name), 'utf8')),
    binary: async (name) => {
      const b = await readFile(join(dir, name));
      return b.buffer.slice(b.byteOffset, b.byteOffset + b.length);
    },
  });
}
