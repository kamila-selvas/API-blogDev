/**
 * Aplicación Express de API 2 (cms-builder-api).
 * Expone:
 * - GET  /health
 * - POST /generaciones        (protegido con X-Service-Key)
 * - GET  /trabajos            (protegido con X-Service-Key)
 * - GET  /trabajos/:id        (protegido con X-Service-Key)
 * - GET  /preview/:slug/*     (archivos estáticos compilados por Astro)
 */
import express from 'express';
import cors from 'cors';
import fs from 'node:fs';
import path from 'node:path';
import { cargarConfig } from './config.js';
import { ejecutarGeneracionSitio } from './builder.js';
import { renderizarSitioServerless } from './serverlessRender.js';
import { generarArchivosSeo } from './seoFiles.js';

export function crearApp(overrides = {}) {
  const config = cargarConfig(overrides);
  const app = express();
  const registroTrabajos = new Map();

  app.use(cors());
  app.use(express.json());

  // Middleware de autenticación inter-servicios
  function validarServiceKey(req, res, next) {
    const key = req.header('X-Service-Key');
    if (!key || key !== config.serviceKey) {
      return res.status(401).json({
        error: {
          codigo: 'NO_AUTENTICADO',
          mensaje: 'Cabecera X-Service-Key inválida o ausente.',
          detalles: []
        }
      });
    }
    return next();
  }

  app.get('/health', (_req, res) => {
    res.status(200).json({
      status: 'ok',
      servicio: 'cms-builder-api',
      motor: 'Astro SSG',
      api1_url: config.api1Url
    });
  });

  app.post('/generaciones', validarServiceKey, async (req, res) => {
    const { despliegue_id, sitio_id, motivo } = req.body || {};
    if (!despliegue_id || !sitio_id || !motivo) {
      return res.status(400).json({
        error: {
          codigo: 'DATOS_INCOMPLETOS',
          mensaje: 'Se requieren despliegue_id, sitio_id y motivo.',
          detalles: []
        }
      });
    }

    const promesaTrabajo = ejecutarGeneracionSitio(
      { despliegue_id, sitio_id, motivo },
      config,
      registroTrabajos
    );

    // En Vercel serverless esperamos la ejecución ligera antes de responder para que el callback complete
    if (req.query.sync === 'true' || process.env.VERCEL) {
      const resultado = await promesaTrabajo;
      return res.status(202).json(resultado);
    }

    return res.status(202).json({
      despliegue_id,
      sitio_id,
      motivo,
      estado: 'EN_PROCESO',
      mensaje: 'Generación con Astro aceptada y en ejecución.'
    });
  });

  app.get('/trabajos', validarServiceKey, (_req, res) => {
    res.status(200).json(Array.from(registroTrabajos.values()));
  });

  app.get('/trabajos/:id', validarServiceKey, (req, res) => {
    const trabajo = registroTrabajos.get(Number(req.params.id));
    if (!trabajo) {
      return res.status(404).json({
        error: { codigo: 'NO_ENCONTRADO', mensaje: 'Trabajo de generación no encontrado.', detalles: [] }
      });
    }
    return res.status(200).json(trabajo);
  });

  // Servir sitios compilados en /preview/{slug}/ (con reconstrucción bajo demanda en Vercel si /tmp está frío)
  fs.mkdirSync(config.outputRootDir, { recursive: true });
  app.use('/preview/:slug', async (req, _res, next) => {
    try {
      const slug = req.params.slug;
      const destDir = path.join(config.outputRootDir, slug);
      if (process.env.VERCEL && !fs.existsSync(path.join(destDir, 'index.html'))) {
        const sitioId = slug === 'landing' ? 2 : 1;
        const r = await fetch(`${config.api1Url}/api/v1/exportacion/sitios/${sitioId}`, {
          headers: { 'X-Service-Key': config.serviceKey }
        });
        if (r.ok) {
          const datos = await r.json();
          fs.mkdirSync(destDir, { recursive: true });
          await renderizarSitioServerless(destDir, { ...datos, meta: { api3_public_url: config.api3PublicUrl } }, config.astroTemplateDir);
          await generarArchivosSeo(destDir, datos);
        }
      }
    } catch {
      // Continuar a static middleware
    }
    next();
  });
  app.use('/preview', express.static(config.outputRootDir, { index: 'index.html' }));

  return { app, config, registroTrabajos };
}
