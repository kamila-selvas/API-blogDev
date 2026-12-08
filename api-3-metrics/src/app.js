/**
 * Aplicación Express + GraphQL de API 3 (cms-metrics-api).
 */
import express from 'express';
import cors from 'cors';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { graphql } from 'graphql';
import { MetricsStore } from './store.js';
import { schema, crearRootValue } from './schema.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..');

export function crearApp(overrides = {}) {
  const port = Number(overrides.port ?? process.env.PORT ?? 3003);
  const serviceKey = overrides.serviceKey ?? process.env.SERVICE_KEY ?? 'clave-servicio-secreta-cms-2026';
  const storePath =
    overrides.storePath !== undefined
      ? overrides.storePath
      : process.env.VERCEL
        ? '/tmp/metrics-store.json'
        : process.env.STORE_PATH
          ? path.resolve(ROOT_DIR, process.env.STORE_PATH)
          : path.join(ROOT_DIR, 'data', 'metrics-store.json');

  const store = new MetricsStore(storePath);
  const rootValue = crearRootValue(store, serviceKey);
  const app = express();

  app.use(cors());
  app.use(express.json());

  app.get('/health', (_req, res) => {
    res.status(200).json({
      status: 'ok',
      servicio: 'cms-metrics-api',
      protocolo: 'GraphQL'
    });
  });

  app.get(['/', '/graphql'], (_req, res) => {
    res.status(200).type('html').send(`<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>API 3 — Servicio de Métricas GraphQL</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #F3F4EF; color: #1E2321; margin: 0; padding: 40px 20px; }
    .card { max-width: 720px; margin: 0 auto; background: #fff; border: 1px solid #DCE0D6; border-radius: 12px; padding: 28px; }
    .badge { display: inline-block; background: #EFEBF6; color: #6E5B92; font-weight: 600; font-size: 12px; padding: 4px 10px; border-radius: 999px; }
    h1 { margin: 12px 0 8px; font-size: 24px; }
    p { color: #5B6560; line-height: 1.6; }
    pre { background: #1E2321; color: #F3F4EF; padding: 14px; border-radius: 8px; overflow-x: auto; font-size: 13px; }
    code { font-family: ui-monospace, monospace; }
  </style>
</head>
<body>
  <div class="card">
    <span class="badge">GraphQL · ONLINE</span>
    <h1>API 3 — Métricas para Sitios Estáticos (cms-metrics-api)</h1>
    <p>Este endpoint recibe consultas y mutaciones GraphQL mediante <strong>POST /graphql</strong> (usado por API 1 y los sitios estáticos).</p>
    <p><strong>Health check:</strong> <a href="/health">/health</a></p>
    <pre><code>type Query {
  metricas(sitioId: Int!, fechaInicio: String, fechaFin: String): MetricasSitio
}

type Mutation {
  registrarVisita(sitioId: Int!, ruta: String!, usuarioHash: String, duracionSegundos: Float, fuente: String, fecha: String): ResultadoRegistro!
  registrarSearchConsole(sitioId: Int!, impresiones: Int!, clics: Int!, posicionMedia: Float!, fecha: String): ResultadoRegistro!
}</code></pre>
  </div>
</body>
</html>`);
  });

  app.post('/graphql', async (req, res) => {
    const { query, variables, operationName } = req.body || {};
    if (!query || typeof query !== 'string') {
      return res.status(400).json({
        errors: [{ message: 'Se requiere el campo "query" en la petición GraphQL.' }]
      });
    }

    const result = await graphql({
      schema,
      source: query,
      rootValue,
      contextValue: { serviceKey: req.header('X-Service-Key') },
      variableValues: variables || {},
      operationName
    });

    const tieneErrorAuth = result.errors?.some((e) => e.message.startsWith('NO_AUTENTICADO'));
    if (tieneErrorAuth) {
      return res.status(401).json(result);
    }

    return res.status(200).json(result);
  });

  return { app, config: { port, serviceKey, storePath }, store };
}
