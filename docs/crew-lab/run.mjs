#!/usr/bin/env node
import { readFile } from 'node:fs/promises';
import { Newsroom } from './crew.mjs';
import { storefront, playtest } from './examples.mjs';
import { createRanker } from './local-ranker.mjs';

const [source = 'shop', gguf] = process.argv.slice(2);
let ranker;
try {
  const input =
    source === 'shop'
      ? storefront()
      : source === 'game'
        ? playtest()
        : JSON.parse(await readFile(source, 'utf8'));
  const plan = input.format === 'shelf-pilot/review-v1' ? input.plan : input;
  if (gguf) ranker = await createRanker(gguf);
  const room = new Newsroom(plan, { ranker });
  await room.start();
  if (room.status !== 'approval') throw Error(room.message || '未进入待审核状态。');
  process.stdout.write(JSON.stringify(room.record(), null, 2) + '\n');
} catch (error) {
  process.stderr.write(error.message + '\n');
  process.exitCode = 1;
} finally {
  await ranker?.close();
}
