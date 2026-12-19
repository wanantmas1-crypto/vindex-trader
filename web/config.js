// Vindex Trader frontend runtime configuration.
// This file may be replaced during deployment to inject public environment values.
// Do NOT put secrets here. Values are visible to browser users.
(function () {
  window.VINDEX_CONFIG = window.VINDEX_CONFIG || {};
  if (typeof window.VINDEX_API_BASE_URL === 'undefined') window.VINDEX_API_BASE_URL = '';
  if (typeof window.VINDEX_WS_URL === 'undefined') window.VINDEX_WS_URL = '';
  if (typeof window.VINDEX_ENVIRONMENT === 'undefined') window.VINDEX_ENVIRONMENT = '';
  // Optional: set to 'true' to force read-only remote UI behavior.
  if (typeof window.VINDEX_READ_ONLY_REMOTE === 'undefined') window.VINDEX_READ_ONLY_REMOTE = '';
})();
