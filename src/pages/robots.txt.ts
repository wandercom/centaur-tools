// Serve robots.txt as text/plain with explicit AI user-agent rules.
import type { APIRoute } from 'astro';
import { synthetic } from '../hosting.mjs';
import devRules from '../data/robots.txt?raw';
import staticRules from '../data/static-robots.txt?raw';

// The standalone adapter previously served public/robots.txt before middleware.
const body = synthetic ? 'User-agent: *\nDisallow: /\n' : import.meta.env.PROD ? staticRules : devRules;

export const GET: APIRoute = () =>
  new Response(body, {
    status: 200,
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
