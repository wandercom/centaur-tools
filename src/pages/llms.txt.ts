import type { APIRoute } from 'astro';
import {claims, pages, featuredArticle} from '../data/centaur';
export const GET: APIRoute = () => new Response([
  '# Centaur', '', '> '+claims.summary, '', '## Start here',
  ...pages.map(p=>'- ['+p.title+'](https://centaur.tools'+p.href+')'),
  '', '## Featured writing', '- ['+featuredArticle.title+']('+featuredArticle.href+'): '+featuredArticle.note,
  '', '## Related tools', '- [Exemplar](https://exemplar.tools/)', '- [Pact](https://pact.tools/)', '',
].join('\n'), {headers:{'Content-Type':'text/markdown; charset=utf-8'}});
