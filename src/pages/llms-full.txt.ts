import type { APIRoute } from 'astro';
import {claims, pages, articles} from '../data/centaur';
export const GET: APIRoute = () => new Response([
  '# Centaur: '+claims.headline, '', claims.summary, '',
  '## Practice', 'Define the result, the boundaries, and the acceptance evidence before work starts. Interrupt for material human decisions. Keep status and evidence available without requiring continuous attention.',
  '', '## Chiron', 'A software factory with separate implementation, independent testing, validation, and orchestration roles. Evidence supports acceptance; project release authority remains separate.',
  '', '## Hylonome', 'Reusable, versioned design language grounded in human review. Separate measurements from inferred design roles and check the rendered result.',
  '', '## Pages', ...pages.map(p=>'- ['+p.title+'](https://centaur.tools'+p.href+')'),
  '', '## Essays by Jeremy McEntire', ...articles.map(a=>'- ['+a.title+']('+a.href+') ('+a.date+'; '+a.source+'): '+a.note), '',
].join('\n'), {headers:{'Content-Type':'text/markdown; charset=utf-8','Vary':'Accept'}});
