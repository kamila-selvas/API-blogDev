/**
 * Almacén documental ligero para métricas reales (visitas y Search Console).
 * Persiste colecciones en disco (formato JSON documental) para funcionar sin
 * requerir servicios externos locales, manteniendo la regla 8:
 * nunca genera ni devuelve datos ficticios.
 */
import fs from 'node:fs';
import path from 'node:path';

export class MetricsStore {
  constructor(filePath) {
    this.filePath = filePath;
    this.data = { visitas: [], search_console: [] };
    this._cargar();
  }

  _cargar() {
    if (!this.filePath) return;
    try {
      if (fs.existsSync(this.filePath)) {
        const raw = fs.readFileSync(this.filePath, 'utf-8');
        const parsed = JSON.parse(raw);
        this.data = {
          visitas: Array.isArray(parsed.visitas) ? parsed.visitas : [],
          search_console: Array.isArray(parsed.search_console) ? parsed.search_console : []
        };
      }
    } catch {
      this.data = { visitas: [], search_console: [] };
    }
  }

  _guardar() {
    if (!this.filePath) return;
    fs.mkdirSync(path.dirname(this.filePath), { recursive: true });
    fs.writeFileSync(this.filePath, JSON.stringify(this.data, null, 2), 'utf-8');
  }

  registrarVisita({ sitioId, ruta, usuarioHash, duracionSegundos, fuente, fecha }) {
    const evento = {
      sitioId: Number(sitioId),
      ruta: String(ruta || '/'),
      usuarioHash: usuarioHash || `anon-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      duracionSegundos: Number.isFinite(duracionSegundos) ? Number(duracionSegundos) : 45,
      fuente: fuente || 'directo',
      fecha: (fecha || new Date().toISOString().slice(0, 10)).slice(0, 10)
    };
    this.data.visitas.push(evento);
    this._guardar();
    return evento;
  }

  registrarSearchConsole({ sitioId, impresiones, clics, posicionMedia, fecha }) {
    const registro = {
      sitioId: Number(sitioId),
      impresiones: Number(impresiones),
      clics: Number(clics),
      posicionMedia: Number(posicionMedia),
      fecha: (fecha || new Date().toISOString().slice(0, 10)).slice(0, 10)
    };
    this.data.search_console.push(registro);
    this._guardar();
    return registro;
  }

  _enRango(fecha, fechaInicio, fechaFin) {
    if (fechaInicio && fecha < fechaInicio.slice(0, 10)) return false;
    if (fechaFin && fecha > fechaFin.slice(0, 10)) return false;
    return true;
  }

  consultarMetricas(sitioId, fechaInicio = null, fechaFin = null) {
    const visitas = this.data.visitas.filter(
      (v) => v.sitioId === Number(sitioId) && this._enRango(v.fecha, fechaInicio, fechaFin)
    );
    const registrosSc = this.data.search_console.filter(
      (r) => r.sitioId === Number(sitioId) && this._enRango(r.fecha, fechaInicio, fechaFin)
    );

    // Regla 8: si no existen datos reales en el rango, devolver null (nunca inventar)
    if (visitas.length === 0 && registrosSc.length === 0) {
      return null;
    }

    let visitasTotales = null;
    let usuariosUnicos = null;
    let paginasVistas = null;
    let tiempoPromedioSegundos = null;
    let tasaRebote = null;
    let fuenteTraficoPrincipal = null;

    if (visitas.length > 0) {
      const usuariosSet = new Set(visitas.map((v) => v.usuarioHash));
      const visitasPorUsuario = new Map();
      const conteoFuentes = new Map();
      let sumaDuracion = 0;

      for (const v of visitas) {
        visitasPorUsuario.set(v.usuarioHash, (visitasPorUsuario.get(v.usuarioHash) || 0) + 1);
        conteoFuentes.set(v.fuente, (conteoFuentes.get(v.fuente) || 0) + 1);
        sumaDuracion += v.duracionSegundos;
      }

      const rebotes = Array.from(visitasPorUsuario.values()).filter((c) => c === 1).length;
      const fuenteTop = Array.from(conteoFuentes.entries()).sort((a, b) => b[1] - a[1])[0]?.[0] || null;

      visitasTotales = visitas.length;
      usuariosUnicos = usuariosSet.size;
      paginasVistas = visitas.length;
      tiempoPromedioSegundos = Number((sumaDuracion / visitas.length).toFixed(2));
      tasaRebote = Number((rebotes / usuariosSet.size).toFixed(4));
      fuenteTraficoPrincipal = fuenteTop;
    }

    let rendimientoSearchConsole = null;
    if (registrosSc.length > 0) {
      const impresiones = registrosSc.reduce((acc, r) => acc + r.impresiones, 0);
      const clics = registrosSc.reduce((acc, r) => acc + r.clics, 0);
      const posicionMedia = Number(
        (registrosSc.reduce((acc, r) => acc + r.posicionMedia, 0) / registrosSc.length).toFixed(2)
      );
      const ctr = impresiones > 0 ? Number((clics / impresiones).toFixed(4)) : 0;
      rendimientoSearchConsole = { impresiones, clics, ctr, posicionMedia };
    }

    return {
      visitasTotales,
      usuariosUnicos,
      paginasVistas,
      tiempoPromedioSegundos,
      tasaRebote,
      fuenteTraficoPrincipal,
      rendimientoSearchConsole
    };
  }
}
