/**
 * Pruebas automatizadas de API 3 (cms-metrics-api):
 * - Autenticación X-Service-Key para consultar métricas
 * - Regla 8: retorna null cuando no existen datos reales (nunca inventa cifras)
 * - Registro de visitas reales y rendimiento de Search Console + filtrado por fechas
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { crearApp } from '../src/app.js';

const SERVICE_KEY = 'clave-test-api3';

const QUERY_METRICAS = `
query ObtenerMetricas($sitioId: Int!, $fechaInicio: String, $fechaFin: String) {
  metricas(sitioId: $sitioId, fechaInicio: $fechaInicio, fechaFin: $fechaFin) {
    visitasTotales
    usuariosUnicos
    paginasVistas
    tiempoPromedioSegundos
    tasaRebote
    fuenteTraficoPrincipal
    rendimientoSearchConsole {
      impresiones
      clics
      ctr
      posicionMedia
    }
  }
}
`;

async function iniciarServidor(app) {
  return new Promise((resolve) => {
    const server = http.createServer(app);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}` });
    });
  });
}

test('API 3 rechaza consulta de métricas sin X-Service-Key (401)', async () => {
  const { app } = crearApp({ serviceKey: SERVICE_KEY, storePath: null });
  const { server, url } = await iniciarServidor(app);
  try {
    const res = await fetch(`${url}/graphql`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: QUERY_METRICAS, variables: { sitioId: 1 } })
    });
    assert.equal(res.status, 401);
  } finally {
    server.close();
  }
});

test('API 3 devuelve metricas: null cuando no hay datos reales (Regla 8)', async () => {
  const { app } = crearApp({ serviceKey: SERVICE_KEY, storePath: null });
  const { server, url } = await iniciarServidor(app);
  try {
    const res = await fetch(`${url}/graphql`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Service-Key': SERVICE_KEY
      },
      body: JSON.stringify({ query: QUERY_METRICAS, variables: { sitioId: 1 } })
    });
    assert.equal(res.status, 200);
    const body = await res.json();
    assert.equal(body.errors, undefined);
    assert.equal(body.data.metricas, null);
  } finally {
    server.close();
  }
});

test('API 3 calcula métricas agregadas reales tras registrar visitas y Search Console', async () => {
  const { app } = crearApp({ serviceKey: SERVICE_KEY, storePath: null });
  const { server, url } = await iniciarServidor(app);
  try {
    // 1. Registrar 3 visitas de 2 usuarios
    const mutVisita = `
      mutation ($sitioId: Int!, $ruta: String!, $usuarioHash: String, $duracionSegundos: Float, $fuente: String, $fecha: String) {
        registrarVisita(sitioId: $sitioId, ruta: $ruta, usuarioHash: $usuarioHash, duracionSegundos: $duracionSegundos, fuente: $fuente, fecha: $fecha) {
          ok
        }
      }
    `;
    const visitas = [
      { sitioId: 1, ruta: 'index', usuarioHash: 'u1', duracionSegundos: 60, fuente: 'google', fecha: '2026-11-10' },
      { sitioId: 1, ruta: 'post-1', usuarioHash: 'u1', duracionSegundos: 120, fuente: 'google', fecha: '2026-11-10' },
      { sitioId: 1, ruta: 'index', usuarioHash: 'u2', duracionSegundos: 30, fuente: 'github', fecha: '2026-11-11' }
    ];
    for (const v of visitas) {
      const r = await fetch(`${url}/graphql`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: mutVisita, variables: v })
      });
      assert.equal(r.status, 200);
    }

    // 2. Registrar datos de Search Console
    const mutSc = `
      mutation ($sitioId: Int!, $impresiones: Int!, $clics: Int!, $posicionMedia: Float!, $fecha: String) {
        registrarSearchConsole(sitioId: $sitioId, impresiones: $impresiones, clics: $clics, posicionMedia: $posicionMedia, fecha: $fecha) {
          ok
        }
      }
    `;
    const rSc = await fetch(`${url}/graphql`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Service-Key': SERVICE_KEY },
      body: JSON.stringify({
        query: mutSc,
        variables: { sitioId: 1, impresiones: 1000, clics: 80, posicionMedia: 7.5, fecha: '2026-11-10' }
      })
    });
    assert.equal(rSc.status, 200);

    // 3. Consultar métricas agregadas
    const res = await fetch(`${url}/graphql`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Service-Key': SERVICE_KEY },
      body: JSON.stringify({
        query: QUERY_METRICAS,
        variables: { sitioId: 1, fechaInicio: '2026-11-01', fechaFin: '2026-11-30' }
      })
    });
    assert.equal(res.status, 200);
    const { data } = await res.json();
    assert.equal(data.metricas.visitasTotales, 3);
    assert.equal(data.metricas.usuariosUnicos, 2);
    assert.equal(data.metricas.tiempoPromedioSegundos, 70);
    assert.equal(data.metricas.tasaRebote, 0.5);
    assert.equal(data.metricas.fuenteTraficoPrincipal, 'google');
    assert.equal(data.metricas.rendimientoSearchConsole.impresiones, 1000);
    assert.equal(data.metricas.rendimientoSearchConsole.clics, 80);
    assert.equal(data.metricas.rendimientoSearchConsole.ctr, 0.08);
    assert.equal(data.metricas.rendimientoSearchConsole.posicionMedia, 7.5);

    // 4. Rango sin datos debe devolver null (Regla 8)
    const resVacio = await fetch(`${url}/graphql`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Service-Key': SERVICE_KEY },
      body: JSON.stringify({
        query: QUERY_METRICAS,
        variables: { sitioId: 1, fechaInicio: '2025-01-01', fechaFin: '2025-01-31' }
      })
    });
    const bodyVacio = await resVacio.json();
    assert.equal(bodyVacio.data.metricas, null);
  } finally {
    server.close();
  }
});
