import { backend, synthetic } from './hosting.mjs';

export function readApi(page: URL, path: string, headers?: HeadersInit): Promise<Response> {
  const target = new URL(path, synthetic ? backend : page);
  if (synthetic && (target.origin !== backend || !target.pathname.startsWith('/api/'))) {
    throw new Error('Invalid API path');
  }
  return fetch(target, { headers, redirect: synthetic ? 'manual' : 'follow' });
}
