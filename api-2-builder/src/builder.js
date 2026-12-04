/**
 * Motor de compilación Astro SSG y despliegue para API 2.
 * Flujo oficial:
 * 1. Solicita a API 1 el contenido publicado: GET /api/v1/exportacion/sitios/{sitio_id}
 * 2. Escribe los datos en la plantilla Astro y ejecuta `astro build` (en cola secuencial)
 * 3. Copia la salida estática a dist-sites/{slug}/ y genera sitemap.xml, robots.txt y rss.xml
 * 4. Despliega automáticamente a GitHub Pages (repo local + commit + push) o Vercel si está configurado;
 *    en cualquier otro sitio sirve la vista previa en /preview/{slug}/
 * 5. Notifica el resultado a API 1: POST /api/v1/despliegues/{despliegue_id}/resultado
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { build as astroBuild } from 'astro';
import { generarArchivosSeo } from './seoFiles.js';
import { renderizarSitioServerless } from './serverlessRender.js';

const execFileAsync = promisify(execFile);

// Cola secuencial para evitar que dos compilaciones simultáneas sobrescriban cms-export.json
let colaCompilacion = Promise.resolve();

function encolar(tarea) {
  const resultado = colaCompilacion.then(tarea, tarea);
  colaCompilacion = resultado.catch(() => {});
  return resultado;
}

async function ejecutarGit(repoDir, args) {
  const { stdout, stderr } = await execFileAsync('git', args, {
    cwd: repoDir,
    windowsHide: true,
    timeout: 60000
  });
  return { stdout: stdout.trim(), stderr: stderr.trim() };
}

async function desplegarEnGitHubPages(destDir, exportData, despliegueId, motivo, config) {
  const repoDir = config.githubRepoDir;
  const sitio = exportData.sitio || {};

  // 1. Limpiar archivos HTML antiguos (ej. posts archivados) conservando .git, README y assets
  const entradasActuales = await fs.readdir(repoDir, { withFileTypes: true });
  for (const entrada of entradasActuales) {
    if (entrada.isFile() && entrada.name.toLowerCase().endsWith('.html')) {
      await fs.rm(path.join(repoDir, entrada.name), { force: true });
    }
  }

  // 2. Copiar todos los archivos compilados por Astro + SEO al repositorio del blog
  await fs.cp(destDir, repoDir, { recursive: true, force: true });

  // 3. Registrar cambios en Git (commit solo si hubo diferencias reales)
  await ejecutarGit(repoDir, ['add', '-A']);
  const { stdout: statusOut } = await ejecutarGit(repoDir, ['status', '--porcelain']);
  if (statusOut.length > 0) {
    await ejecutarGit(repoDir, ['commit', '-m', `cms: despliegue #${despliegueId} (${motivo})`]);
  }

  // 4. Push automático a GitHub Pages si está habilitado
  if (config.githubAutoPush) {
    if (config.githubToken) {
      const { stdout: remoteUrl } = await ejecutarGit(repoDir, ['remote', 'get-url', 'origin']);
      const authUrl = remoteUrl.replace(/^https:\/\//, `https://x-access-token:${config.githubToken}@`);
      await ejecutarGit(repoDir, ['push', authUrl, `HEAD:${config.githubBranch}`]);
    } else {
      await ejecutarGit(repoDir, ['push', 'origin', config.githubBranch]);
    }
  }

  const urlPublica = (sitio.url_destino || 'https://kamila-selvas.github.io').replace(/\/$/, '') + '/';
  return urlPublica;
}

async function listarArchivosRecursivos(dir, baseDir = dir) {
  const entradas = await fs.readdir(dir, { withFileTypes: true });
  const lista = [];
  for (const entrada of entradas) {
    const rutaCompleta = path.join(dir, entrada.name);
    if (entrada.isDirectory()) {
      lista.push(...(await listarArchivosRecursivos(rutaCompleta, baseDir)));
    } else {
      const rutaRelativa = path.relative(baseDir, rutaCompleta).replace(/\\/g, '/');
      const contenido = await fs.readFile(rutaCompleta);
      lista.push({
        file: rutaRelativa,
        data: contenido.toString('base64'),
        encoding: 'base64'
      });
    }
  }
  return lista;
}

async function desplegarEnVercel(destDir, sitioSlug, config) {
  const files = await listarArchivosRecursivos(destDir);
  const projectName = config.vercelProjectName || `cms-${sitioSlug}`;
  const res = await fetch('https://api.vercel.com/v13/deployments', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${config.vercelToken}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      name: projectName,
      files,
      projectSettings: { framework: null }
    })
  });
  if (!res.ok) {
    const detalle = await res.text();
    throw new Error(`Vercel respondió HTTP ${res.status}: ${detalle.slice(0, 200)}`);
  }
  const body = await res.json();
  return body.url ? `https://${body.url}` : `${config.publicBaseUrl}/preview/${sitioSlug}/`;
}

export async function reportarResultadoApi1(config, despliegueId, payload) {
  const url = `${config.api1Url}/api/v1/despliegues/${despliegueId}/resultado`;
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Service-Key': config.serviceKey
      },
      body: JSON.stringify(payload)
    });
    if (!res.ok) {
      const txt = await res.text();
      console.error(`[API 2] Callback a API 1 devolvió ${res.status}: ${txt}`);
    }
    return res.ok;
  } catch (err) {
    console.error(`[API 2] No se pudo contactar API 1 para callback: ${err.message}`);
    return false;
  }
}

export function ejecutarGeneracionSitio({ despliegue_id, sitio_id, motivo }, config, registroTrabajos) {
  const trabajo = {
    despliegue_id,
    sitio_id,
    motivo,
    estado: 'EN_PROCESO',
    url_resultado: null,
    detalle_error: null,
    iniciado_en: new Date().toISOString(),
    finalizado_en: null,
    archivos_generados: []
  };
  registroTrabajos.set(despliegue_id, trabajo);

  return encolar(async () => {
    try {
      // 1. Obtener contenido publicado desde API 1
      const urlExport = `${config.api1Url}/api/v1/exportacion/sitios/${sitio_id}`;
      const resExport = await fetch(urlExport, {
        method: 'GET',
        headers: { 'X-Service-Key': config.serviceKey }
      });

      if (!resExport.ok) {
        const bodyErr = await resExport.text();
        throw new Error(`API 1 rechazó la exportación (HTTP ${resExport.status}): ${bodyErr.slice(0, 200)}`);
      }

      const exportData = await resExport.json();
      const sitioSlug = (exportData.sitio?.slug || `sitio-${sitio_id}`).replace(/[^a-z0-9-_]/gi, '-');

      // Salvaguarda adicional: solo compilar publicaciones en estado PUBLICADA
      const soloPublicadas = (exportData.publicaciones || []).filter(
        (p) => !p.estado || p.estado === 'PUBLICADA'
      );

      const datosParaAstro = {
        ...exportData,
        publicaciones: soloPublicadas,
        meta: {
          api3_public_url: config.api3PublicUrl || ''
        }
      };

      // 2. Compilar sitio estático (Astro SSG en servidor tradicional; renderizador ligero en Vercel)
      const destDir = path.join(config.outputRootDir, sitioSlug);
      await fs.rm(destDir, { recursive: true, force: true });
      await fs.mkdir(destDir, { recursive: true });

      if (process.env.VERCEL) {
        await renderizarSitioServerless(destDir, datosParaAstro, config.astroTemplateDir);
      } else {
        const dataFilePath = path.join(config.astroTemplateDir, 'src', 'data', 'cms-export.json');
        await fs.mkdir(path.dirname(dataFilePath), { recursive: true });
        await fs.writeFile(dataFilePath, JSON.stringify(datosParaAstro, null, 2), 'utf-8');

        const astroDistDir = path.join(config.astroTemplateDir, 'dist');
        await fs.rm(astroDistDir, { recursive: true, force: true });
        await astroBuild({
          root: config.astroTemplateDir,
          logLevel: 'silent'
        });
        await fs.cp(astroDistDir, destDir, { recursive: true });
      }
      await generarArchivosSeo(destDir, datosParaAstro);

      const archivos = await fs.readdir(destDir);
      trabajo.archivos_generados = archivos;

      // 5. Desplegar según destino configurado: GitHub Pages -> Vercel -> Preview local
      let urlResultado = `${config.publicBaseUrl}/preview/${sitioSlug}/`;
      if (config.githubRepoDir && sitioSlug === config.githubSiteSlug) {
        urlResultado = await desplegarEnGitHubPages(destDir, datosParaAstro, despliegue_id, motivo, config);
      } else if (config.vercelToken) {
        urlResultado = await desplegarEnVercel(destDir, sitioSlug, config);
      }

      trabajo.estado = 'COMPLETADO';
      trabajo.url_resultado = urlResultado;
      trabajo.finalizado_en = new Date().toISOString();

      // 6. Reportar éxito a API 1
      await reportarResultadoApi1(config, despliegue_id, {
        estado: 'COMPLETADO',
        url_resultado: urlResultado
      });

      return trabajo;
    } catch (error) {
      trabajo.estado = 'FALLIDO';
      trabajo.detalle_error = error.message || 'Error desconocido al compilar con Astro.';
      trabajo.finalizado_en = new Date().toISOString();

      await reportarResultadoApi1(config, despliegue_id, {
        estado: 'FALLIDO',
        detalle_error: trabajo.detalle_error
      });

      return trabajo;
    }
  });
}
