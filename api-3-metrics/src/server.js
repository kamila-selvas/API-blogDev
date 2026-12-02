/**
 * Punto de entrada HTTP de API 3 (cms-metrics-api).
 */
import { crearApp } from './app.js';

const { app, config } = crearApp();

app.listen(config.port, () => {
  console.log(`[API 3 - cms-metrics-api] GraphQL escuchando en http://localhost:${config.port}/graphql`);
});
