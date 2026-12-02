/**
 * Generación de archivos técnicos de SEO (sitemap.xml, robots.txt, rss.xml)
 * a partir de los datos exportados por API 1.
 */
import fs from 'node:fs/promises';
import path from 'node:path';

function escaparXml(texto = '') {
  return String(texto)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

export async function generarArchivosSeo(destDir, exportData) {
  const sitio = exportData.sitio || {};
  const cfg = sitio.configuracion || {};
  const baseUrl = (sitio.url_destino || 'https://kamila-selvas.github.io').replace(/\/$/, '');
  const publicaciones = exportData.publicaciones || [];
  const ahoraIso = new Date().toISOString();

  // 1. sitemap.xml
  const urls = [
    { loc: `${baseUrl}/index.html`, lastmod: ahoraIso },
    { loc: `${baseUrl}/blog.html`, lastmod: ahoraIso },
    ...publicaciones.map((p) => ({
      loc: `${baseUrl}/${p.slug}.html`,
      lastmod: p.updated_at || p.published_at || ahoraIso
    }))
  ];

  const sitemapXml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls
  .map(
    (u) => `  <url>
    <loc>${escaparXml(u.loc)}</loc>
    <lastmod>${escaparXml(u.lastmod)}</lastmod>
  </url>`
  )
  .join('\n')}
</urlset>
`;

  // 2. robots.txt
  const robotsTxt = `User-agent: *
Allow: /

Sitemap: ${baseUrl}/sitemap.xml
`;

  // 3. rss.xml
  const itemsRss = publicaciones
    .map((p) => {
      const link = `${baseUrl}/${p.slug}.html`;
      const pubDate = new Date(p.published_at || p.created_at || Date.now()).toUTCString();
      return `    <item>
      <title>${escaparXml(p.titulo)}</title>
      <link>${escaparXml(link)}</link>
      <guid>${escaparXml(link)}</guid>
      <pubDate>${pubDate}</pubDate>
      <description>${escaparXml(p.resumen || p.titulo)}</description>
    </item>`;
    })
    .join('\n');

  const rssXml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>${escaparXml(sitio.nombre || 'BlogDev')}</title>
    <link>${escaparXml(baseUrl)}</link>
    <description>${escaparXml(cfg.bio || 'Blog técnico generado con Astro SSG')}</description>
    <language>es</language>
${itemsRss}
  </channel>
</rss>
`;

  await Promise.all([
    fs.writeFile(path.join(destDir, 'sitemap.xml'), sitemapXml, 'utf-8'),
    fs.writeFile(path.join(destDir, 'robots.txt'), robotsTxt, 'utf-8'),
    fs.writeFile(path.join(destDir, 'rss.xml'), rssXml, 'utf-8')
  ]);
}
