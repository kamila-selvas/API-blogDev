/**
 * Punto de entrada HTTP de API 2 (cms-builder-api).
 */
import { crearApp } from './app.js';

const { app, config } = crearApp();

app.listen(config.port, () => {
  console.log(`[API 2 - cms-builder-api] Escuchando en http://localhost:${config.port}`);
  console.log(`[API 2] Conectada a API 1: ${config.api1Url}`);
});
