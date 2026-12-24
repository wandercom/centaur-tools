const mode = process.env.CENTAUR_DEPLOYMENT_MODE ?? 'legacy';
if (mode !== 'legacy' && mode !== 'synthetic') {
  throw new Error('Invalid deployment mode');
}

export const synthetic = mode === 'synthetic';
const localBackend = 'http://127.0.0.1:8000';

/** @param {string | undefined} value @returns {string} */
function requireOrigin(value) {
  const url = value && URL.canParse(value) ? new URL(value) : null;
  if (!url || url.origin !== value || url.port === '0') {
    throw new Error('Invalid synthetic frontend origin');
  }
  const loopback = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname);
  if (url.protocol !== 'https:' && !(url.protocol === 'http:' && loopback)) {
    throw new Error('Invalid synthetic frontend origin');
  }
  // URL validates bracketed IPv6 but also accepts non-DNS hostnames.
  const label = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
  if (!url.hostname.startsWith('[') &&
      (url.hostname.length > 253 || !url.hostname.split('.').every(part => label.test(part)))) {
    throw new Error('Invalid synthetic frontend origin');
  }
  return url.origin;
}

if (synthetic && process.env.CENTAUR_API_URL !== localBackend) {
  throw new Error('Invalid synthetic API origin');
}

export const frontend = synthetic ? requireOrigin(process.env.CENTAUR_FRONTEND_URL) : 'https://centaur.tools';
export const backend = synthetic ? localBackend : process.env.CENTAUR_API_URL || 'http://centaur-api.flycast:8000';
