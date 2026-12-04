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
