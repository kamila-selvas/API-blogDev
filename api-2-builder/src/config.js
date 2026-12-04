/**
 * Configuración central de API 2 (cms-builder-api).
 * Lee variables de entorno (y archivo .env si existe) con valores por defecto
 * compatibles con API 1 (cms-core-api) y el repositorio GitHub Pages del blog.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..');
const DEFAULT_GITHUB_REPO_DIR = path.resolve(ROOT_DIR, '..', 'kamila-selvas.github.io');

function cargarArchivoEnv() {
  const envPath = path.join(ROOT_DIR, '.env');
  if (!fs.existsSync(envPath)) return {};
  const vars = {};
  const lineas = fs.readFileSync(envPath, 'utf-8').split(/\r?\n/);
  for (const linea of lineas) {
    const limpia = linea.trim();
    if (!limpia || limpia.startsWith('#')) continue;
    const idx = limpia.indexOf('=');
    if (idx === -1) continue;
    const clave = limpia.slice(0, idx).trim();
    const valor = limpia.slice(idx + 1).trim();
    vars[clave] = valor;
  }
  return vars;
}

export function cargarConfig(overrides = {}) {
  const envFile = cargarArchivoEnv();
  const leer = (key, fallback = '') => process.env[key] ?? envFile[key] ?? fallback;

  const githubRepoDir =
    overrides.githubRepoDir !== undefined
      ? overrides.githubRepoDir
      : leer('GITHUB_REPO_DIR', fs.existsSync(DEFAULT_GITHUB_REPO_DIR) ? DEFAULT_GITHUB_REPO_DIR : '');

  const autoPushRaw =
    overrides.githubAutoPush !== undefined
      ? String(overrides.githubAutoPush)
      : leer('GITHUB_AUTO_PUSH', 'true');

  return {
    port: Number(overrides.port ?? leer('PORT', '3002')),
    api1Url: (overrides.api1Url ?? leer('API1_URL', 'http://localhost:8000')).replace(/\/$/, ''),
    serviceKey: overrides.serviceKey ?? leer('SERVICE_KEY', 'clave-servicio-secreta-cms-2026'),
    publicBaseUrl: (overrides.publicBaseUrl ?? leer('PUBLIC_BASE_URL', 'http://localhost:3002')).replace(/\/$/, ''),
    api3PublicUrl: overrides.api3PublicUrl ?? leer('API3_PUBLIC_URL', 'http://localhost:3003/graphql'),
    vercelToken: overrides.vercelToken ?? leer('VERCEL_TOKEN', ''),
    vercelProjectName: overrides.vercelProjectName ?? leer('VERCEL_PROJECT_NAME', ''),
    githubRepoDir,
    githubBranch: overrides.githubBranch ?? leer('GITHUB_BRANCH', 'main'),
    githubSiteSlug: overrides.githubSiteSlug ?? leer('GITHUB_SITE_SLUG', 'blogdev'),
    githubAutoPush: autoPushRaw.toLowerCase() !== 'false',
    githubToken: overrides.githubToken ?? leer('GITHUB_TOKEN', ''),
    astroTemplateDir: overrides.astroTemplateDir ?? path.join(ROOT_DIR, 'astro-template'),
    outputRootDir: overrides.outputRootDir ?? (process.env.VERCEL ? '/tmp/dist-sites' : path.join(ROOT_DIR, 'dist-sites'))
  };
}
