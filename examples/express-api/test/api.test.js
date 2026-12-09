import assert from 'node:assert/strict';
import { once } from 'node:events';
import { existsSync, writeFileSync } from 'node:fs';
import { hostname } from 'node:os';
import { before, after, test } from 'node:test';
import { createRequire } from 'node:module';
import { createApp } from '../app.js';

const require = createRequire(import.meta.url);
const cases = [];
const requests = [];
let server;
let base;
let id;
before(async () => {
  server = createApp().listen(0, '127.0.0.1');
  await once(server, 'listening');
  base = `http://127.0.0.1:${server.address().port}`;
});
after(async () => {
  if (server) {
    const closed = new Promise((resolve, reject) => server.close(err => err ? reject(err) : resolve()));
    server.closeAllConnections();
    await closed;
  }
  const failed = cases.filter(item => item.status === 'FAIL').length;
  writeFileSync('test-results.json', JSON.stringify({
    runtime: { node: process.version, express: require('express/package.json').version,
      hostname: hostname(), docker: existsSync('/.dockerenv'), cwd: process.cwd() },
    total: cases.length, passed: cases.length - failed, failed, cases, requests,
  }, null, 2));
});

async function request(method, path, body, raw = false) {
  const response = await fetch(base + path, {
    method, headers: body === undefined ? {} : { 'content-type': 'application/json' },
    body: body === undefined ? undefined : raw ? body : JSON.stringify(body),
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  requests.push({ method, path, status: response.status, request: body ?? null, response: data });
  return { status: response.status, data, headers: response.headers, text };
}

function scenario(name, fn) {
  test(name, async () => {
    try {
      await fn();
      cases.push({ name, status: 'PASS' });
    } catch (error) {
      cases.push({ name, status: 'FAIL', error: error.message });
      throw error;
    }
  });
}

scenario('GET /health returns 200 and service identity', async () => {
  const r = await request('GET', '/health');
  assert.equal(r.status, 200);
  assert.deepEqual(r.data, { status: 'ok', service: 'express-sandbox-demo' });
  assert.match(r.headers.get('content-type'), /application\/json/);
});
scenario('GET /api/todos initially empty', async () => {
  const r = await request('GET', '/api/todos');
  assert.equal(r.status, 200);
  assert.deepEqual(r.data, { items: [] });
});
scenario('POST valid todo returns 201, trims title and sets Location', async () => {
  const r = await request('POST', '/api/todos', { title: '  Test Express trong sandbox  ' });
  assert.equal(r.status, 201);
  assert.ok(Number.isInteger(r.data.id));
  id = r.data.id;
  assert.deepEqual(r.data, { id, title: 'Test Express trong sandbox', completed: false });
  assert.equal(r.headers.get('location'), `/api/todos/${id}`);
});
scenario('GET created todo returns stored data', async () => {
  const r = await request('GET', `/api/todos/${id}`);
  assert.equal(r.status, 200);
  assert.equal(r.data.title, 'Test Express trong sandbox');
  assert.equal(r.data.completed, false);
});
scenario('POST missing title returns 400', async () => {
  const r = await request('POST', '/api/todos', {});
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_title');
});
scenario('POST whitespace title returns 400', async () => {
  const r = await request('POST', '/api/todos', { title: '   ' });
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_title');
});
scenario('POST numeric title returns 400', async () => {
  const r = await request('POST', '/api/todos', { title: 123 });
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_title');
});
scenario('POST title over 120 characters returns 400', async () => {
  const r = await request('POST', '/api/todos', { title: 'x'.repeat(121) });
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_title');
});
scenario('POST unsupported fields returns 400', async () => {
  const r = await request('POST', '/api/todos', { title: 'x', completed: true });
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_title');
});
scenario('PATCH completed=true returns updated todo', async () => {
  const r = await request('PATCH', `/api/todos/${id}`, { completed: true });
  assert.equal(r.status, 200); assert.equal(r.data.completed, true);
});
scenario('PATCH wrong completed type returns 400', async () => {
  const r = await request('PATCH', `/api/todos/${id}`, { completed: 'true' });
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_completed');
});
scenario('PATCH extra fields returns 400', async () => {
  const r = await request('PATCH', `/api/todos/${id}`, { completed: false, title: 'override' });
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_completed');
});
scenario('GET list preserves update and rejects invalid writes', async () => {
  const r = await request('GET', '/api/todos');
  assert.equal(r.status, 200);
  assert.deepEqual(r.data.items, [{ id, title: 'Test Express trong sandbox', completed: true }]);
});
scenario('GET unknown todo returns 404', async () => {
  const r = await request('GET', '/api/todos/999999');
  assert.equal(r.status, 404); assert.equal(r.data.error, 'todo_not_found');
});
scenario('GET non-numeric id returns 400', async () => {
  const r = await request('GET', '/api/todos/abc');
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_id');
});
scenario('POST malformed JSON returns JSON error 400', async () => {
  const r = await request('POST', '/api/todos', '{broken', true);
  assert.equal(r.status, 400); assert.equal(r.data.error, 'invalid_json');
});
scenario('POST body over 16 KiB returns 413', async () => {
  const r = await request('POST', '/api/todos', { title: 'x'.repeat(17000) });
  assert.equal(r.status, 413); assert.equal(r.data.error, 'body_too_large');
});
scenario('GET unknown route returns JSON 404', async () => {
  const r = await request('GET', '/does-not-exist');
  assert.equal(r.status, 404); assert.equal(r.data.error, 'route_not_found');
});
scenario('DELETE existing todo returns empty 204', async () => {
  const r = await request('DELETE', `/api/todos/${id}`);
  assert.equal(r.status, 204); assert.equal(r.text, '');
});
scenario('GET deleted todo returns 404', async () => {
  const r = await request('GET', `/api/todos/${id}`);
  assert.equal(r.status, 404); assert.equal(r.data.error, 'todo_not_found');
});
scenario('DELETE same todo again returns 404', async () => {
  const r = await request('DELETE', `/api/todos/${id}`);
  assert.equal(r.status, 404); assert.equal(r.data.error, 'todo_not_found');
});
scenario('GET final list is empty', async () => {
  const r = await request('GET', '/api/todos');
  assert.equal(r.status, 200); assert.deepEqual(r.data.items, []);
});
