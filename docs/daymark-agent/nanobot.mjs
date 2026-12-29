/*
 * Browser port of selected nanobot Session, ToolRegistry, and MemoryStore logic.
 * HKUDS/nanobot @ c969fd951e59b6f908322cb77e8bb562cfca8944
 * Copyright (c) 2025-present Xubin Ren and the nanobot contributors.
 * Distributed under the MIT license, reproduced in LICENSE.nanobot.txt.
 *
 * Daymark only exposes local, side-effect-free tools. Documents are data.
 * Session import projects text; no provider state, file path, or tool call is replayed.
 */
const object = x => x && typeof x === 'object' && !Array.isArray(x);
const lookupKey = name => String(name).toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

function coerce(value) {
  if (value == null || value === '') return {};
  if (typeof value !== 'string') return value;
  const text = value.trim();
  if (!text) return {};
  return /^[{[]/.test(text) ? JSON.parse(text) : text;
}

// Mirrors nanobot/agent/tools/registry.py. Restricted views share live tools
// but own a separate cached schema snapshot. Excluded tools stay undiscoverable.
export class ToolRegistry {
  #catalog;
  #disabled;
  #definitions;
  #revision = -1;

  constructor(catalog = { tools: new Map(), revision: 0 }, disabled = []) {
    this.#catalog = catalog;
    this.#disabled = new Set(disabled);
  }

  register(tool) {
    if (this.#disabled.size) throw Error('受限视图不能修改工具。');
    this.#catalog.tools.set(tool.name, tool);
    this.#catalog.revision++;
    return this;
  }

  unregister(name) {
    if (this.#disabled.size) throw Error('受限视图不能修改工具。');
    this.#catalog.tools.delete(name);
    this.#catalog.revision++;
  }

  excluding(names) {
    return new ToolRegistry(this.#catalog, [...this.#disabled, ...names]);
  }

  get(name) {
    if (!this.#disabled.has(name)) return this.#catalog.tools.get(name);
  }

  get toolNames() {
    return [...this.#catalog.tools.keys()].filter(name => this.get(name));
  }

  definitions() {
    if (this.#revision !== this.#catalog.revision) {
      this.#revision = this.#catalog.revision;
      const rank = n => Number(n.startsWith('mcp_'));
      this.#definitions = this.toolNames
        .sort((a, b) => rank(a) - rank(b) || a.localeCompare(b))
        .map(name => {
          const { description, parameters } = this.get(name);
          return { type: 'function', function: { name, description, parameters } };
        });
    }
    return this.#definitions;
  }

  prepareCall(name, input) {
    const tool = this.get(name);
    if (!tool) {
      const candidates = this.toolNames.filter(n => lookupKey(n) === lookupKey(name));
      throw Error('没有可用工具 ' + name + (candidates.length === 1 ? '，是否指 ' + candidates[0] + '？' : ''));
    }
    let args = coerce(input);
    const { properties = {}, required = [] } = tool.parameters;
    if (object(args) && Object.keys(args).length === 1 && Object.hasOwn(args, 'arguments') &&
        !Object.hasOwn(properties, 'arguments')) args = coerce(args.arguments);
    if (!object(args)) throw Error('工具参数应为 JSON 对象。');
    for (const key of required) if (!Object.hasOwn(args, key)) throw Error('缺少参数 ' + key);
    // The Daymark tools use only scalar JSON arguments. Reject unknown keys.
    for (const [key, val] of Object.entries(args)) {
      if (!Object.hasOwn(properties, key)) throw Error('未知参数 ' + key);
      const def = properties[key];
      if ((def.type === 'integer' ? !Number.isInteger(val) : typeof val !== def.type) ||
          (def.enum && !def.enum.includes(val))) throw Error('无效参数 ' + key);
    }
    return { tool, args };
  }

  execute(name, input) {
    const { tool, args } = this.prepareCall(name, input);
    return tool.execute(args);
  }
}

function asText(content) {
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) return content
    .filter(block => block?.type === 'text' && typeof block.text === 'string')
    .map(block => block.text).join('\n');
  return '';
}

// The public text projection of nanobot/session/manager.py, without SQLite.
export class Session {
  constructor({ key = 'daymark:local', messages = [], last_consolidated = 0 } = {}) {
    this.key = key;
    this.messages = [...messages];
    this.lastArchived = Number.isInteger(last_consolidated) &&
      last_consolidated >= 0 && last_consolidated <= messages.length ? last_consolidated : 0;
  }

  addMessage(role, content, fields = {}) {
    this.messages.push({ role, content, timestamp: new Date().toISOString(), ...fields });
  }

  replayMessages(end = this.messages.length) {
    return this.messages.slice(this.lastArchived, end);
  }

  history(maxMessages = 0) {
    const messages = this.replayMessages();
    let from = maxMessages > 0 ? Math.max(0, messages.length - maxMessages) : 0;
    // Keep the whole user turn at the left edge of a bounded context.
    while (from > 0 && messages[from]?.role !== 'user') from--;
    return messages.slice(from).flatMap(m => {
      if (m?._command || !['user', 'assistant'].includes(m?.role)) return [];
      const content = asText(m.content);
      return content.trim() ? [{ role: m.role, content, timestamp: m.timestamp }] : [];
    });
  }

  snapshot() {
    return { key: this.key, created_at: this.messages[0]?.timestamp ?? null,
      updated_at: this.messages.at(-1)?.timestamp ?? null, metadata: {}, messages: this.history() };
  }
}

// Persisted history entries use the MemoryStore cursor/timestamp/content protocol.
// Report invalid records, and never mix a tool payload into the searchable text.
export function readJournal(raw, since = -1) {
  const entries = [], ignored = [];
  const seen = new Set();
  for (const [index, line] of raw.split(/\r?\n/).entries()) {
    if (!line.trim()) continue;
    let row;
    try { row = JSON.parse(line); } catch { ignored.push(index + 1); continue; }
    if (!Number.isSafeInteger(row?.cursor) || row.cursor < 0 ||
        typeof row.timestamp !== 'string' || typeof row.content !== 'string' ||
        (row.session_key != null && typeof row.session_key !== 'string') ||
        seen.has(row.cursor)) { ignored.push(index + 1); continue; }
    seen.add(row.cursor);
    if (row.cursor > since) entries.push({ cursor: row.cursor, timestamp: row.timestamp,
      content: row.content, line: index + 1 });
  }
  return { entries, ignored };
}
