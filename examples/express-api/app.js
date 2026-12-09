import express from 'express';

// A fresh app owns its own in-memory data. Restarting clears the demo tasks.
export function createApp() {
  const app = express();
  const todos = new Map();
  let nextId = 1;
  app.disable('x-powered-by');
  app.use(express.json({ limit: '16kb', strict: true }));

  app.get('/health', (_req, res) => res.json({ status: 'ok', service: 'express-sandbox-demo' }));
  app.get('/api/todos', (_req, res) => res.json({ items: [...todos.values()] }));

  app.post('/api/todos', (req, res) => {
    const body = req.body;
    if (!body || Array.isArray(body) || typeof body.title !== 'string' ||
        !body.title.trim() || body.title.trim().length > 120 ||
        Object.keys(body).some(key => key !== 'title')) {
      return res.status(400).json({ error: 'invalid_title', message: 'Provide only title: 1–120 characters.' });
    }
    const todo = { id: nextId++, title: body.title.trim(), completed: false };
    todos.set(todo.id, todo);
    return res.status(201).location(`/api/todos/${todo.id}`).json(todo);
  });

  app.use('/api/todos/:id', (req, res, next) => {
    if (!/^[1-9]\d*$/.test(req.params.id) || !Number.isSafeInteger(Number(req.params.id))) {
      return res.status(400).json({ error: 'invalid_id' });
    }
    const todo = todos.get(Number(req.params.id));
    if (!todo) return res.status(404).json({ error: 'todo_not_found' });
    res.locals.todo = todo;
    return next();
  });

  app.get('/api/todos/:id', (_req, res) => res.json(res.locals.todo));
  app.patch('/api/todos/:id', (req, res) => {
    const body = req.body;
    if (!body || Array.isArray(body) || typeof body.completed !== 'boolean' ||
        Object.keys(body).length !== 1) {
      return res.status(400).json({ error: 'invalid_completed', message: 'Provide only completed: true or false.' });
    }
    res.locals.todo.completed = body.completed;
    return res.json(res.locals.todo);
  });
  app.delete('/api/todos/:id', (_req, res) => {
    todos.delete(res.locals.todo.id);
    return res.status(204).end();
  });

  app.use((_req, res) => res.status(404).json({ error: 'route_not_found' }));
  app.use((err, _req, res, _next) => {
    if (err.type === 'entity.parse.failed') return res.status(400).json({ error: 'invalid_json' });
    if (err.type === 'entity.too.large') return res.status(413).json({ error: 'body_too_large' });
    return res.status(500).json({ error: 'internal_error' });
  });
  return app;
}
