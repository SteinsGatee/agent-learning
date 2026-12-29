// One protocol for a browser Web Worker and a Node worker_thread.
import { investigate } from './research.mjs';

function execute(payload, send) {
  try {
    send({ result: investigate(payload) });
  } catch (error) {
    send({ error: error.message, code: error.code });
  }
}
if (typeof self !== 'undefined') {
  self.onmessage = (e) => execute(e.data, (result) => self.postMessage(result));
} else {
  const { parentPort } = await import('node:worker_threads');
  parentPort.on('message', (payload) => execute(payload, (result) => parentPort.postMessage(result)));
}
