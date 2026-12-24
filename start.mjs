// Astro loads middleware lazily. Validate runtime settings before it can listen.
import './src/hosting.mjs';

await import('./dist/server/entry.mjs');
