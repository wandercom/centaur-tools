import type { APIRoute } from 'astro';
import reference from '../data/registry-api.md?raw';
export const GET: APIRoute = () => new Response(reference, {headers:{'Content-Type':'text/markdown; charset=utf-8'}});
