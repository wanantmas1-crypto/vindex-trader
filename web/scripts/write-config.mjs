import fs from 'fs';
import path from 'path';

const out = path.resolve('config.js');
const apiBase = (process.env.VINDEX_API_BASE_URL || '').trim();
const wsUrl = (process.env.VINDEX_WS_URL || '').trim();
const environment = (process.env.VINDEX_ENVIRONMENT || '').trim();
const readOnlyRemote = (process.env.VINDEX_READ_ONLY_REMOTE || '').trim();

// Only inject public, non-secret values. Never inject tokens/passwords.
const js = `// Generated at build time from Vercel environment variables.
// Do NOT put secrets here. Values are visible to browser users.
(function () {
  window.VINDEX_CONFIG = window.VINDEX_CONFIG || {};
  window.VINDEX_API_BASE_URL = ${JSON.stringify(apiBase)};
  window.VINDEX_WS_URL = ${JSON.stringify(wsUrl)};
  window.VINDEX_ENVIRONMENT = ${JSON.stringify(environment)};
  window.VINDEX_READ_ONLY_REMOTE = ${JSON.stringify(readOnlyRemote)};
})();
`;
fs.writeFileSync(out, js, 'utf8');
console.log('Wrote config.js with public runtime config');
