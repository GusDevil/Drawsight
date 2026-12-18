import { readFile, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FILTERED_FILES = [
  'forecasts.json',
  'week.json',
  'wayback.json',
  'scorecard.json',
  'meta.json',
];

const workerSource = await readFile(new URL('../../worker/index.js', import.meta.url));
const { publicData } = await import(`data:text/javascript;base64,${workerSource.toString('base64')}`);

export async function sanitizePublicData(directory = path.resolve('site/data')) {
  const outputs = await Promise.all(FILTERED_FILES.map(async name => {
    const file = path.join(directory, name);
    const data = JSON.parse(await readFile(file, 'utf8'));
    return [file, await publicData(name, data)];
  }));
  for (const [file, data] of outputs) {
    await writeFile(file, JSON.stringify(data) + '\n', 'utf8');
  }
  await rm(path.join(directory, 'machine.json'), {force: true});
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  sanitizePublicData().catch(error => {
    console.error(`Public data sanitization failed: ${error.message}`);
    process.exitCode = 1;
  });
}
