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
import { cargarConfig } from './config.js';
import { ejecutarGeneracionSitio } from './builder.js';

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

    // En modo normal responde 202 de inmediato para no superar el timeout de 5s de API 1
    if (req.query.sync === 'true') {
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

  // Servir sitios compilados por Astro en /preview/{slug}/
  fs.mkdirSync(config.outputRootDir, { recursive: true });
  app.use('/preview', express.static(config.outputRootDir, { index: 'index.html' }));

  return { app, config, registroTrabajos };
}
