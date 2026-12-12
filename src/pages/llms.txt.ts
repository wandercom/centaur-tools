import type { APIRoute } from 'astro';
import {claims, pages, articles} from '../data/centaur';
export const GET: APIRoute = () => new Response([
  '# Centaur', '', '> '+claims.summary, '', '## Start here',
  ...pages.map(p=>'- ['+p.title+'](https://centaur.tools'+p.href+')'),
  '', '## Featured writing', '- [Productivity]('+articles[0].href+'): '+articles[0].note,
  '', '## Related tools', '- [Exemplar](https://exemplar.tools/)', '- [Pact](https://pact.tools/)', '',
].join('\n'), {headers:{'Content-Type':'text/markdown; charset=utf-8'}});
