import router from '../../router/index.js';

/**
 * Ejecuta fetch adjuntando el token JWT almacenado en sessionStorage.
 * Si el backend responde 401, limpia la sesión y redirige al login.
 */
export async function authFetch(url, options = {}) {
  const token = sessionStorage.getItem('token');
  const headers = { ...(options.headers || {}) };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const response = await fetch(url, { ...options, headers });
  if (response.status === 401) {
    sessionStorage.clear();
    router.replace('/?timeout=true');
  }
  return response;
}
