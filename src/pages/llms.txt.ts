import type { APIRoute } from 'astro';
import {claims, pages, featuredArticle, herd} from '../data/centaur';
export const GET: APIRoute = () => new Response([
  '# Centaur', '', '> '+claims.summary, '', '## Start here',
  ...pages.map(p=>'- ['+p.title+'](https://centaur.tools'+p.href+')'),
  '', '## The herd', ...herd.map(t=>'- '+(t.href ? '['+t.name+']('+new URL(t.href, 'https://centaur.tools')+')' : t.name)+': '+(t.markdownTitle ?? t.title)),
  '', '## Featured writing', '- ['+featuredArticle.title+']('+featuredArticle.href+'): '+featuredArticle.note,
  '', '## Related tools', '- [Exemplar](https://exemplar.tools/)', '- [Wander Labs](https://labs.wander.com/)', '',
].join('\n'), {headers:{'Content-Type':'text/markdown; charset=utf-8'}});
