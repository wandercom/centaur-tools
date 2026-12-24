import type { APIRoute } from 'astro';
import body from '../../data/capabilities.yaml?raw';

export const GET: APIRoute = () =>
  new Response(body, { headers: { 'Content-Type': 'application/yaml' } });
