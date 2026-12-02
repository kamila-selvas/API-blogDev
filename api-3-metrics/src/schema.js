/**
 * Esquema GraphQL y resolvers de API 3 (cms-metrics-api).
 * Coincide exactamente con la query ObtenerMetricas definida en API 1 (app/integrations/api3_client.py).
 */
import { buildSchema } from 'graphql';

export const schema = buildSchema(`
  type RendimientoSearchConsole {
    impresiones: Int
    clics: Int
    ctr: Float
    posicionMedia: Float
  }

  type MetricasSitio {
    visitasTotales: Int
    usuariosUnicos: Int
    paginasVistas: Int
    tiempoPromedioSegundos: Float
    tasaRebote: Float
    fuenteTraficoPrincipal: String
    rendimientoSearchConsole: RendimientoSearchConsole
  }

  type ResultadoRegistro {
    ok: Boolean!
    mensaje: String!
  }

  type Query {
    metricas(sitioId: Int!, fechaInicio: String, fechaFin: String): MetricasSitio
  }

  type Mutation {
    registrarVisita(
      sitioId: Int!
      ruta: String!
      usuarioHash: String
      duracionSegundos: Float
      fuente: String
      fecha: String
    ): ResultadoRegistro!

    registrarSearchConsole(
      sitioId: Int!
      impresiones: Int!
      clics: Int!
      posicionMedia: Float!
      fecha: String
    ): ResultadoRegistro!
  }
`);

export function crearRootValue(store, serviceKey) {
  function exigirServiceKey(context) {
    if (!context?.serviceKey || context.serviceKey !== serviceKey) {
      throw new Error('NO_AUTENTICADO: Cabecera X-Service-Key inválida o ausente.');
    }
  }

  return {
    metricas: ({ sitioId, fechaInicio, fechaFin }, context) => {
      exigirServiceKey(context);
      return store.consultarMetricas(sitioId, fechaInicio || null, fechaFin || null);
    },

    registrarVisita: ({ sitioId, ruta, usuarioHash, duracionSegundos, fuente, fecha }) => {
      store.registrarVisita({ sitioId, ruta, usuarioHash, duracionSegundos, fuente, fecha });
      return { ok: true, mensaje: 'Visita registrada correctamente.' };
    },

    registrarSearchConsole: ({ sitioId, impresiones, clics, posicionMedia, fecha }, context) => {
      exigirServiceKey(context);
      store.registrarSearchConsole({ sitioId, impresiones, clics, posicionMedia, fecha });
      return { ok: true, mensaje: 'Registro de Search Console guardado.' };
    }
  };
}
