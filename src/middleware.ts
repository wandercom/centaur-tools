import type { MiddlewareHandler } from 'astro';

import { backend, synthetic } from './hosting.mjs';

const SECURITY_HEADERS: Record<string, string> = {
  'Strict-Transport-Security': 'max-age=63072000; includeSubDomains; preload',
  'Content-Security-Policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' https://avatars.githubusercontent.com data:; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
  'X-Frame-Options': 'DENY',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
};

// Agent-readiness: explicit content-types for files Astro's static handler
// mis-detects (extensionless, or exotic types). Most of our agent-readiness
// files are served by Astro endpoints now — this covers remaining public/ files.
const CONTENT_TYPE_OVERRIDES: Record<string, string> = {
  '/.well-known/capabilities.yaml': 'application/yaml',
};

// Advertise the current editorial representation; existing API URLs remain available.
const ROOT_LINK_HEADER =
  '</.well-known/api-catalog>; rel="api-catalog", ' +
  '</llms.txt>; rel="alternate"; type="text/markdown", ' +
  '</llms-full.txt>; rel="alternate"; type="text/markdown"';

function addSecurityHeaders(response: Response): Response {
  const headers = new Headers(response.headers);
  for (const [key, value] of Object.entries(SECURITY_HEADERS)) {
    headers.set(key, value);
  }
  if (synthetic) headers.set('X-Robots-Tag', 'noindex, nofollow');
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

export const onRequest: MiddlewareHandler = async (context, next) => {
  const url = new URL(context.request.url);

  if (synthetic) {
    // Public discovery describes the live service and its enabled providers.
    if (url.pathname.startsWith('/.well-known/') ||
        /^\/(?:llms(?:-full)?\.txt|registry-api\.txt|sitemap\.xml)\/?$/.test(url.pathname)) {
      return addSecurityHeaders(new Response(null, { status: 404 }));
    }
  }

  // Agent-readiness: markdown content negotiation on /.
  // Agents sending Accept: text/markdown get rewritten to /llms-full.txt
  // (which is now a real Astro endpoint returning text/markdown).
  if (!synthetic && url.pathname === '/') {
    const accept = context.request.headers.get('accept') || '';
    if (/text\/markdown/i.test(accept)) {
      return context.rewrite('/llms-full.txt');
    }
  }

  if (url.pathname.startsWith('/api/')) {
    const target = `${backend}${url.pathname}${url.search}`;
    const headers = synthetic ? new Headers() : new Headers(context.request.headers);
    if (synthetic) {
      // Only application headers cross the edge. Fetch sets Host and framing.
      for (const name of ['accept', 'authorization', 'cookie', 'content-type', 'content-encoding', 'if-match', 'if-none-match']) {
        const value = context.request.headers.get(name);
        if (value !== null) headers.set(name, value);
      }
    }
    headers.delete('host');
    // Don't request compressed responses — let the outer server handle compression
    headers.delete('accept-encoding');

    const init: RequestInit = {
      method: context.request.method,
      headers,
      redirect: 'manual',
    };

    if (context.request.method !== 'GET' && context.request.method !== 'HEAD') {
      init.body = context.request.body;
      // @ts-ignore - duplex required for streaming request bodies
      init.duplex = 'half';
    }

    const response = await fetch(target, init);

    // Pass through response, stripping transfer/encoding headers that don't apply
    const respHeaders = new Headers(response.headers);
    respHeaders.delete('content-encoding');
    respHeaders.delete('transfer-encoding');

    return addSecurityHeaders(new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers: respHeaders,
    }));
  }

  const response = await next();

  // Apply content-type overrides for agent-readiness files served by Astro's
  // static handler (which doesn't know about extensionless well-known URIs).
  const override = CONTENT_TYPE_OVERRIDES[url.pathname];
  const headers = new Headers(response.headers);
  if (override) {
    headers.set('Content-Type', override);
  }
  // Keep the HTML and Markdown homepage representations separate in caches.
  if (!synthetic && url.pathname === '/') {
    headers.set('Link', ROOT_LINK_HEADER);
    headers.append('Vary', 'Accept');
  }

  return addSecurityHeaders(new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  }));
};
