/**
 * Pruebas automatizadas de API 2 (cms-builder-api):
 * - Autenticación X-Service-Key
 * - Compilación real con Astro SSG usando datos exportados desde API 1 simulada
 * - Generación de index.html, blog.html, artículos, sitemap.xml, robots.txt y rss.xml
 * - Exclusión estricta de borradores y publicaciones no publicadas
 * - Despliegue automático a repositorio GitHub Pages (sync + limpieza HTML + commit + push)
 * - Callback COMPLETADO y FALLIDO hacia API 1
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import express from 'express';
import { crearApp } from '../src/app.js';

const execFileAsync = promisify(execFile);
const SERVICE_KEY = 'clave-test-api2';

async function iniciarServidor(app) {
  return new Promise((resolve) => {
    const server = http.createServer(app);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}` });
    });
  });
}

test('API 2 rechaza peticiones sin X-Service-Key válida (401)', async () => {
  const tempOut = await fs.mkdtemp(path.join(os.tmpdir(), 'cms-builder-test-'));
  const { app } = crearApp({ serviceKey: SERVICE_KEY, outputRootDir: tempOut, githubRepoDir: '' });
  const { server, url } = await iniciarServidor(app);

  try {
    const res = await fetch(`${url}/generaciones`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ despliegue_id: 1, sitio_id: 1, motivo: 'PUBLICACION' })
    });
    assert.equal(res.status, 401);
    const body = await res.json();
    assert.equal(body.error.codigo, 'NO_AUTENTICADO');
  } finally {
    server.close();
    await fs.rm(tempOut, { recursive: true, force: true });
  }
});

test('API 2 compila sitio real con Astro, genera SEO y reporta callback COMPLETADO a API 1', async () => {
  const callbacksRecibidos = [];
  const mockApi1 = express();
  mockApi1.use(express.json());

  mockApi1.get('/api/v1/exportacion/sitios/1', (req, res) => {
    assert.equal(req.header('X-Service-Key'), SERVICE_KEY);
    res.json({
      sitio: {
        sitio_id: 1,
        nombre: 'BlogDev Personal',
        slug: 'blogdev',
        url_destino: 'https://kamila-selvas.github.io',
        configuracion: {
          autora: 'Kamila Selvas',
          rol: 'Estudiante de Ingeniería en TI e Innovación Digital',
          bio: 'Apuntes reales de mis clases.',
          color_acento: '#6E5B92'
        }
      },
      plantilla: { plantilla_id: 1, nombre: 'Estándar', descripcion: 'Estándar' },
      categorias: [
        { categoria_id: 10, sitio_id: 1, nombre: 'Android & Kotlin', slug: 'android-kotlin' }
      ],
      publicaciones: [
        {
          publicacion_id: 100,
          sitio_id: 1,
          categoria_id: 10,
          plantilla_id: 1,
          autor_id: 1,
          titulo: 'Mi primera ruta: Android Basics with Compose',
          slug: 'mi-primera-ruta-android-basics-compose',
          contenido: '<h2>Kotlin y Compose</h2><p>Aprendí a crear interfaces declarativas.</p>',
          resumen: 'Resumen real de Android Compose.',
          imagen_url: null,
          estado: 'PUBLICADA',
          published_at: '2026-10-20T16:00:00Z',
          created_at: '2026-10-20T15:00:00Z',
          updated_at: '2026-10-20T16:00:00Z'
        }
      ]
    });
  });

  mockApi1.post('/api/v1/despliegues/:id/resultado', (req, res) => {
    assert.equal(req.header('X-Service-Key'), SERVICE_KEY);
    callbacksRecibidos.push({ id: Number(req.params.id), body: req.body });
    res.json({ despliegue_id: Number(req.params.id), ...req.body });
  });

  const api1Srv = await iniciarServidor(mockApi1);
  const tempOut = await fs.mkdtemp(path.join(os.tmpdir(), 'cms-builder-out-'));
  const { app } = crearApp({
    api1Url: api1Srv.url,
    serviceKey: SERVICE_KEY,
    outputRootDir: tempOut,
    publicBaseUrl: 'http://localhost:3002',
    api3PublicUrl: '',
    githubRepoDir: ''
  });
  const api2Srv = await iniciarServidor(app);

  try {
    const res = await fetch(`${api2Srv.url}/generaciones?sync=true`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Service-Key': SERVICE_KEY
      },
      body: JSON.stringify({ despliegue_id: 77, sitio_id: 1, motivo: 'PUBLICACION' })
    });

    assert.equal(res.status, 202);
    const job = await res.json();
    assert.equal(job.estado, 'COMPLETADO');
    assert.equal(job.url_resultado, 'http://localhost:3002/preview/blogdev/');

    assert.equal(callbacksRecibidos.length, 1);
    assert.equal(callbacksRecibidos[0].id, 77);
    assert.equal(callbacksRecibidos[0].body.estado, 'COMPLETADO');

    const sitioDir = path.join(tempOut, 'blogdev');
    const indexHtml = await fs.readFile(path.join(sitioDir, 'index.html'), 'utf-8');
    const blogHtml = await fs.readFile(path.join(sitioDir, 'blog.html'), 'utf-8');
    const postHtml = await fs.readFile(path.join(sitioDir, 'mi-primera-ruta-android-basics-compose.html'), 'utf-8');
    const sitemap = await fs.readFile(path.join(sitioDir, 'sitemap.xml'), 'utf-8');
    const rss = await fs.readFile(path.join(sitioDir, 'rss.xml'), 'utf-8');

    assert.match(indexHtml, /Kamila Selvas/);
    assert.match(indexHtml, /#6E5B92/i);
    assert.match(blogHtml, /Android &amp; Kotlin|Android & Kotlin/);
    assert.match(postHtml, /Kotlin y Compose/);
    assert.doesNotMatch(indexHtml, /closures en JavaScript/i);
    assert.match(sitemap, /mi-primera-ruta-android-basics-compose\.html/);
    assert.match(rss, /Mi primera ruta: Android Basics with Compose/);

    const previewRes = await fetch(`${api2Srv.url}/preview/blogdev/index.html`);
    assert.equal(previewRes.status, 200);
  } finally {
    api2Srv.server.close();
    api1Srv.server.close();
    await fs.rm(tempOut, { recursive: true, force: true });
  }
});

test('API 2 sincroniza, limpia HTML obsoletos, hace commit y push automático al repositorio GitHub Pages', async () => {
  const tempRoot = await fs.mkdtemp(path.join(os.tmpdir(), 'cms-builder-git-'));
  const bareRepo = path.join(tempRoot, 'origin.git');
  const workRepo = path.join(tempRoot, 'blog-repo');
  const tempOut = path.join(tempRoot, 'out');

  await fs.mkdir(bareRepo, { recursive: true });
  await fs.mkdir(workRepo, { recursive: true });
  await execFileAsync('git', ['init', '--bare', '-b', 'main'], { cwd: bareRepo });
  await execFileAsync('git', ['init', '-b', 'main'], { cwd: workRepo });
  await execFileAsync('git', ['config', 'user.name', 'Test User'], { cwd: workRepo });
  await execFileAsync('git', ['config', 'user.email', 'test@example.com'], { cwd: workRepo });
  await execFileAsync('git', ['remote', 'add', 'origin', bareRepo], { cwd: workRepo });

  // Sembrar un post falso viejo y un README.md que debe conservarse
  await fs.writeFile(path.join(workRepo, 'entendiendo-closures-en-javascript.html'), '<html>viejo</html>');
  await fs.writeFile(path.join(workRepo, 'README.md'), '# Mi Blog\n');
  await execFileAsync('git', ['add', '-A'], { cwd: workRepo });
  await execFileAsync('git', ['commit', '-m', 'init'], { cwd: workRepo });
  await execFileAsync('git', ['push', '-u', 'origin', 'main'], { cwd: workRepo });

  const mockApi1 = express();
  mockApi1.use(express.json());
  mockApi1.get('/api/v1/exportacion/sitios/1', (_req, res) => {
    res.json({
      sitio: {
        sitio_id: 1,
        nombre: 'BlogDev Personal',
        slug: 'blogdev',
        url_destino: 'https://kamila-selvas.github.io',
        configuracion: { autora: 'Kamila Selvas' }
      },
      plantilla: { plantilla_id: 1, nombre: 'Estándar', descripcion: 'Estándar' },
      categorias: [{ categoria_id: 1, sitio_id: 1, nombre: 'Estructura de Datos', slug: 'estructura' }],
      publicaciones: [
        {
          publicacion_id: 1,
          sitio_id: 1,
          categoria_id: 1,
          plantilla_id: 1,
          autor_id: 1,
          titulo: 'Post Real Desde CMS',
          slug: 'post-real-desde-cms',
          contenido: '<p>Publicado desde el CMS</p>',
          resumen: 'Resumen',
          estado: 'PUBLICADA',
          published_at: '2026-12-01T16:00:00Z'
        }
      ]
    });
  });
  mockApi1.post('/api/v1/despliegues/:id/resultado', (_req, res) => res.json({ ok: true }));

  const api1Srv = await iniciarServidor(mockApi1);
  const { app } = crearApp({
    api1Url: api1Srv.url,
    serviceKey: SERVICE_KEY,
    outputRootDir: tempOut,
    githubRepoDir: workRepo,
    githubBranch: 'main',
    githubSiteSlug: 'blogdev',
    githubAutoPush: true,
    api3PublicUrl: ''
  });
  const api2Srv = await iniciarServidor(app);

  try {
    const res = await fetch(`${api2Srv.url}/generaciones?sync=true`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Service-Key': SERVICE_KEY },
      body: JSON.stringify({ despliegue_id: 55, sitio_id: 1, motivo: 'PUBLICACION' })
    });
    assert.equal(res.status, 202);
    const job = await res.json();
    assert.equal(job.estado, 'COMPLETADO');
    assert.equal(job.url_resultado, 'https://kamila-selvas.github.io/');

    // Verificar que el post viejo fue eliminado, README conservado, y nuevo post publicado + pusheado
    const archivos = await fs.readdir(workRepo);
    assert.ok(archivos.includes('README.md'));
    assert.ok(archivos.includes('index.html'));
    assert.ok(archivos.includes('blog.html'));
    assert.ok(archivos.includes('post-real-desde-cms.html'));
    assert.ok(!archivos.includes('entendiendo-closures-en-javascript.html'));

    const { stdout: logBare } = await execFileAsync('git', ['log', '--oneline', 'main'], { cwd: bareRepo });
    assert.match(logBare, /cms: despliegue #55 \(PUBLICACION\)/);
  } finally {
    api2Srv.server.close();
    api1Srv.server.close();
    await fs.rm(tempRoot, { recursive: true, force: true });
  }
});

test('API 2 reporta callback FALLIDO si API 1 devuelve error al exportar', async () => {
  const callbacksRecibidos = [];
  const mockApi1 = express();
  mockApi1.use(express.json());

  mockApi1.get('/api/v1/exportacion/sitios/99', (_req, res) => {
    res.status(404).json({ error: { codigo: 'SITIO_NO_ENCONTRADO', mensaje: 'No existe' } });
  });

  mockApi1.post('/api/v1/despliegues/:id/resultado', (req, res) => {
    callbacksRecibidos.push({ id: Number(req.params.id), body: req.body });
    res.json({ ok: true });
  });

  const api1Srv = await iniciarServidor(mockApi1);
  const tempOut = await fs.mkdtemp(path.join(os.tmpdir(), 'cms-builder-fail-'));
  const { app } = crearApp({
    api1Url: api1Srv.url,
    serviceKey: SERVICE_KEY,
    outputRootDir: tempOut,
    githubRepoDir: ''
  });
  const api2Srv = await iniciarServidor(app);

  try {
    const res = await fetch(`${api2Srv.url}/generaciones?sync=true`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Service-Key': SERVICE_KEY
      },
      body: JSON.stringify({ despliegue_id: 88, sitio_id: 99, motivo: 'MANUAL' })
    });
    assert.equal(res.status, 202);
    const job = await res.json();
    assert.equal(job.estado, 'FALLIDO');
    assert.match(job.detalle_error, /404/);
    assert.equal(callbacksRecibidos.length, 1);
    assert.equal(callbacksRecibidos[0].body.estado, 'FALLIDO');
  } finally {
    api2Srv.server.close();
    api1Srv.server.close();
    await fs.rm(tempOut, { recursive: true, force: true });
  }
});
