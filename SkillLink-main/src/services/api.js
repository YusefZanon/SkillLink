const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';

// The access token lives only in memory; the refresh token is an httpOnly cookie.
let accessToken = null;
let refreshPromise = null;
let onSessionExpired = () => {};

export class ApiError extends Error {
  constructor(status, message, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export function setAccessToken(token) {
  accessToken = token;
}

export function getAccessToken() {
  return accessToken;
}

export function setSessionExpiredHandler(handler) {
  onSessionExpired = handler;
}

async function parseError(response) {
  let data = null;
  try {
    data = await response.json();
  } catch {
    // Not JSON (e.g. proxy error page).
  }
  let message = `Request failed (${response.status})`;
  if (typeof data?.detail === 'string') message = data.detail;
  else if (Array.isArray(data?.detail)) message = data.detail[0]?.msg || message;
  else if (response.status >= 500) message = 'The server had a problem. Please try again.';
  return new ApiError(response.status, message, data);
}

/** Exchanges the refresh cookie for a new access token. Concurrent callers share one request. */
export function refreshSession() {
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE_URL}/auth/refresh`, {
      method: 'POST',
      credentials: 'same-origin',
    })
      .then(async (response) => {
        if (!response.ok) throw await parseError(response);
        const data = await response.json();
        accessToken = data.accessToken;
        return data;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

async function rawRequest(endpoint, { method = 'GET', body, headers = {}, signal } = {}) {
  const finalHeaders = { ...headers };
  if (body !== undefined) finalHeaders['Content-Type'] = 'application/json';
  if (accessToken) finalHeaders.Authorization = `Bearer ${accessToken}`;
  return fetch(`${API_BASE_URL}${endpoint}`, {
    method,
    headers: finalHeaders,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: 'same-origin',
    signal,
  });
}

async function request(endpoint, options = {}) {
  let response;
  try {
    response = await rawRequest(endpoint, options);
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError(0, 'Cannot reach the server. Check your connection.');
  }

  // Access token expired: refresh once and retry.
  if (response.status === 401 && options.retry !== false && !endpoint.startsWith('/auth/')) {
    try {
      await refreshSession();
    } catch {
      onSessionExpired();
      throw await parseError(response);
    }
    response = await rawRequest(endpoint, options);
  }

  if (!response.ok) {
    const error = await parseError(response);
    if (response.status === 401 && !endpoint.startsWith('/auth/')) onSessionExpired();
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

function withQuery(endpoint, params) {
  if (!params) return endpoint;
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') query.set(key, value);
  });
  const text = query.toString();
  return text ? `${endpoint}?${text}` : endpoint;
}

export const api = {
  get: (endpoint, params) => request(withQuery(endpoint, params)),
  post: (endpoint, data) => request(endpoint, { method: 'POST', body: data ?? {} }),
  put: (endpoint, data) => request(endpoint, { method: 'PUT', body: data ?? {} }),
  patch: (endpoint, data) => request(endpoint, { method: 'PATCH', body: data ?? {} }),
  delete: (endpoint) => request(endpoint, { method: 'DELETE' }),
};

/**
 * POSTs and reads a Server-Sent Events stream.
 * handlers: { onEvent(eventName, data) }. Resolves when the stream ends.
 */
export async function streamPost(endpoint, data, { onEvent, signal } = {}) {
  const send = () => rawRequest(endpoint, { method: 'POST', body: data, signal });
  let response;
  try {
    response = await send();
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError(0, 'Cannot reach the server. Check your connection.');
  }
  if (response.status === 401) {
    try {
      await refreshSession();
    } catch {
      onSessionExpired();
      throw await parseError(response);
    }
    response = await send();
  }
  if (!response.ok) throw await parseError(response);

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let separator = buffer.indexOf('\n\n');
    while (separator !== -1) {
      const block = buffer.slice(0, separator);
      buffer = buffer.slice(separator + 2);
      let eventName = 'message';
      const dataLines = [];
      block.split('\n').forEach((line) => {
        if (line.startsWith('event:')) eventName = line.slice(6).trim();
        else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart());
      });
      if (dataLines.length) {
        let payload = dataLines.join('\n');
        try {
          payload = JSON.parse(payload);
        } catch {
          // keep raw text
        }
        onEvent?.(eventName, payload);
      }
      separator = buffer.indexOf('\n\n');
    }
  }
}
