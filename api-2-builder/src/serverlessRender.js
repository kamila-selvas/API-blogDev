/**
 * Renderizador HTML ligero para ejecución serverless en Vercel (sistema de archivos de solo lectura).
 * Genera exactamente la misma plantilla morada (#6E5B92) y páginas (index.html, blog.html y <slug>.html).
 */
import fs from 'node:fs/promises';
import path from 'node:path';

function esc(s = '') {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function fmtFecha(iso) {
  if (!iso) return '';
  return new Date(iso).toLocaleDateString('es-MX', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    timeZone: 'UTC'
  });
}

function envolverLayout({ title, description, body, sitio, plantilla, css, api3Url, pageSlug }) {
  const cfg = sitio.configuracion || {};
  const autora = cfg.autora || 'Kamila Selvas';
  const accent = cfg.color_acento || '#6E5B92';
  const beacon = api3Url
    ? `<script>try{fetch(${JSON.stringify(api3Url)},{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:'mutation R($sitioId:Int!,$ruta:String!,$fuente:String){registrarVisita(sitioId:$sitioId,ruta:$ruta,fuente:$fuente){ok}}',variables:{sitioId:${Number(sitio.sitio_id || 1)},ruta:${JSON.stringify(pageSlug)},fuente:document.referrer||'directo'}})}).catch(()=>{})}catch(_){}</script>`
    : '';
  return `<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${esc(title)}</title>
  <meta name="description" content="${esc(description)}" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..600&family=Work+Sans:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>${css} :root { --accent: ${esc(accent)}; }</style>
</head>
<body>
  <header class="site-header">
    <div class="wrap">
      <a class="brand" href="./index.html">${esc(autora)}</a>
      <nav aria-label="Navegación principal">
        <ul class="nav-links">
          <li><a href="./index.html#inicio">Inicio</a></li>
          <li><a href="./blog.html">Blog</a></li>
          <li><a href="./index.html#ultimo-post">Último post</a></li>
          <li><a href="./index.html#redes">Redes</a></li>
        </ul>
      </nav>
    </div>
  </header>
  <main>${body}</main>
  <footer class="site-footer">
    <div class="wrap">
      <span>© ${new Date().getFullYear()} ${esc(autora)} · ${esc(sitio.nombre || 'BlogDev')}</span>
      <span>Plantilla ${esc(plantilla?.nombre || 'Estándar')}</span>
    </div>
  </footer>
  ${beacon}
</body>
</html>`;
}

export async function renderizarSitioServerless(destDir, datos, astroTemplateDir) {
  const sitio = datos.sitio || {};
  const cfg = sitio.configuracion || {};
  const plantilla = datos.plantilla || { nombre: 'Estándar' };
  const categorias = datos.categorias || [];
  const publicaciones = [...(datos.publicaciones || [])].sort(
    (a, b) => new Date(b.published_at || b.created_at || 0).getTime() - new Date(a.published_at || a.created_at || 0).getTime()
  );
  const catMap = new Map(categorias.map((c) => [c.categoria_id, c]));
  const api3Url = datos.meta?.api3_public_url || '';

  const cssPath = path.join(astroTemplateDir, 'src', 'styles', 'global.css');
  const css = await fs.readFile(cssPath, 'utf-8').catch(() => '');

  // Copiar assets públicos (avatar.jpg, svgs)
  const publicDir = path.join(astroTemplateDir, 'public');
  await fs.cp(publicDir, destDir, { recursive: true, force: true }).catch(() => {});

  const autora = cfg.autora || 'Kamila Selvas';
  const rol = cfg.rol || 'Estudiante de Ingeniería en Tecnologías de la Información e Innovación Digital';
  const bio = cfg.bio || 'En este espacio comparto cosas que voy aprendiendo en mis clases. Espero disfrutes de mi contenido.';
  const avatarUrl = cfg.avatar_url || './avatar.jpg';
  const ultimo = publicaciones[0] || null;

  const cardsHtml = publicaciones
    .map((p) => {
      const cat = catMap.get(p.categoria_id);
      return `<li><a class="card" href="./${esc(p.slug)}.html"><div class="card-body">${cat ? `<span class="tag">${esc(cat.nombre)}</span>` : ''}<h3>${esc(p.titulo)}</h3>${p.resumen ? `<p>${esc(p.resumen)}</p>` : ''}<span class="meta-date">${esc(fmtFecha(p.published_at || p.created_at))}</span></div></a></li>`;
    })
    .join('\n');

  const indexBody = `
  <section id="inicio" class="hero"><div class="wrap"><img class="avatar" src="${esc(avatarUrl)}" alt="${esc(autora)}" width="168" height="168" /><div class="hero-text"><span class="eyebrow">${esc(sitio.nombre || 'BlogDev')}</span><h1>${esc(autora)}</h1><p class="role">${esc(rol)}</p><p class="bio">${esc(bio)}</p></div></div></section>
  <section id="blog" class="block"><div class="wrap"><div class="section-head"><h2>Publicaciones recientes</h2><a class="section-link" href="./blog.html">Ver todas →</a></div>${publicaciones.length ? `<ul class="post-carousel">${cardsHtml}</ul>` : '<div class="empty-state">Aún no hay publicaciones publicadas.</div>'}</div></section>
  <section id="ultimo-post" class="block"><div class="wrap"><div class="section-head"><h2>Última publicación</h2></div>${ultimo ? `<article class="featured"><h3>${esc(ultimo.titulo)}</h3><p>${esc(ultimo.resumen || '')}</p><a class="btn" href="./${esc(ultimo.slug)}.html">Leer artículo completo →</a></article>` : '<div class="empty-state">Sin publicaciones destacadas.</div>'}</div></section>
  <section id="redes" class="block"><div class="wrap"><div class="section-head"><h2>Conecta conmigo</h2></div><ul class="social-list"><li><a href="${esc(cfg.github || 'https://github.com/kamila-selvas')}" target="_blank" rel="noopener">GitHub</a></li><li><a href="${esc(cfg.linkedin || 'https://www.linkedin.com/in/kamila-selvas-0b08b9349/')}" target="_blank" rel="noopener">LinkedIn</a></li><li><a href="${esc(cfg.instagram || 'https://www.instagram.com/skam.xy')}" target="_blank" rel="noopener">Instagram</a></li><li><a href="mailto:${esc(cfg.email || 'kamilaselvas@gmail.com')}">Correo</a></li></ul></div></section>`;

  const blogBody = `
  <section class="hero" style="padding:52px 0 28px;"><div class="wrap" style="display:block;"><span class="eyebrow">Archivo completo</span><h1 style="margin-top:8px;">Blog</h1></div></section>
  <section class="block" style="padding-top:28px;"><div class="wrap">${publicaciones.length ? `<div class="posts-grid">${publicaciones.map((p) => `<a class="card" href="./${esc(p.slug)}.html"><div class="card-body">${catMap.get(p.categoria_id) ? `<span class="tag">${esc(catMap.get(p.categoria_id).nombre)}</span>` : ''}<h3>${esc(p.titulo)}</h3>${p.resumen ? `<p>${esc(p.resumen)}</p>` : ''}<span class="meta-date">${esc(fmtFecha(p.published_at || p.created_at))}</span></div></a>`).join('')}</div>` : '<div class="empty-state">No hay artículos publicados todavía.</div>'}</div></section>`;

  await fs.writeFile(
    path.join(destDir, 'index.html'),
    envolverLayout({ title: `${autora} — ${sitio.nombre || 'BlogDev'}`, description: bio, body: indexBody, sitio, plantilla, css, api3Url, pageSlug: 'index' }),
    'utf-8'
  );
  await fs.writeFile(
    path.join(destDir, 'blog.html'),
    envolverLayout({ title: `Blog — ${autora}`, description: `Publicaciones en ${sitio.nombre || 'BlogDev'}`, body: blogBody, sitio, plantilla, css, api3Url, pageSlug: 'blog' }),
    'utf-8'
  );

  for (const pub of publicaciones) {
    const cat = catMap.get(pub.categoria_id);
    const artBody = `<article class="wrap-narrow"><header class="article-header"><p style="margin:0 0 12px;"><a href="./blog.html">← Volver al blog</a></p>${cat ? `<span class="tag">${esc(cat.nombre)}</span>` : ''}<h1>${esc(pub.titulo)}</h1>${pub.resumen ? `<p class="article-summary">${esc(pub.resumen)}</p>` : ''}<div class="meta-date">Publicado el ${esc(fmtFecha(pub.published_at || pub.created_at))} · Por ${esc(autora)}</div></header><div class="article-body">${pub.contenido || ''}</div></article>`;
    await fs.writeFile(
      path.join(destDir, `${pub.slug}.html`),
      envolverLayout({ title: `${pub.titulo} — ${autora}`, description: pub.resumen || pub.titulo, body: artBody, sitio, plantilla, css, api3Url, pageSlug: pub.slug }),
      'utf-8'
    );
  }
}
