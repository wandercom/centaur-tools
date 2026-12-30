import type { APIRoute } from 'astro';
import legacy from '../data/sitemap.xml?raw';
import {pages} from '../data/centaur';
export const GET: APIRoute = () => new Response(
  legacy.replace('</urlset>', [...pages.map(p=>p.href), '/bianor/docs/', '/bianor/herald-api/'].map(href=>'<url><loc>https://centaur.tools'+href+'</loc></url>').join('\n')+'</urlset>'),
  {headers:{'Content-Type':'application/xml; charset=utf-8'}});
