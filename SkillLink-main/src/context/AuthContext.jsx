import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import {
  api, isSessionOver, refreshSession, setAccessToken, setSessionExpiredHandler, withSessionLock,
} from '../services/api';
import { mapUser } from '../utils/format';

const AuthContext = createContext(null);
const RETRY_MS = 5000;

export function homePathFor(role) {
  if (role === 'client') return '/client-dashboard';
  if (role === 'admin') return '/admin';
  return '/dashboard';
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // 'loading' while the saved session is being restored, then 'authenticated' or 'anonymous'.
  // 'unreachable' while the server does not answer: the login may still be valid, so keep trying.
  const [status, setStatus] = useState('loading');

  const applySession = useCallback((data) => {
    setAccessToken(data.accessToken);
    setUser(mapUser(data.user));
    setStatus('authenticated');
    return data.user;
  }, []);

  const clearSession = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setStatus('anonymous');
  }, []);

  const restoreSession = useCallback(
    () => refreshSession().then(applySession).catch((error) => {
      if (isSessionOver(error)) clearSession();
      else setStatus('unreachable');
    }),
    [applySession, clearSession],
  );

  useEffect(() => {
    setSessionExpiredHandler(clearSession);
    restoreSession();
  }, [clearSession, restoreSession]);

  useEffect(() => {
    if (status !== 'unreachable') return undefined;
    const timer = window.setInterval(restoreSession, RETRY_MS);
    return () => window.clearInterval(timer);
  }, [status, restoreSession]);

  const login = useCallback(
    async (email, password, rememberMe) =>
      applySession(await api.post('/auth/login', { email, password, rememberMe })),
    [applySession],
  );

  const register = useCallback(
    async (form) => applySession(await api.post('/auth/register', form)),
    [applySession],
  );

  const logout = useCallback(async () => {
    try {
      await api.post('/auth/logout');
    } finally {
      clearSession();
    }
  }, [clearSession]);

  /** Other devices are logged out; this one continues with the new token from the answer. */
  const changePassword = useCallback(async (currentPassword, newPassword) => {
    await refreshSession();
    return withSessionLock(async () => {
      const result = await api.post('/auth/change-password', { currentPassword, newPassword }, { retry: false });
      setAccessToken(result.accessToken);
      return result.message;
    });
  }, []);

  const reloadUser = useCallback(async () => {
    const fresh = await api.get('/auth/me');
    setUser(mapUser(fresh));
    return fresh;
  }, []);

  const value = useMemo(
    () => ({
      user, status, login, register, logout, changePassword, reloadUser, setUser, restoreSession,
      forceLogout: clearSession,
    }),
    [user, status, login, register, logout, changePassword, reloadUser, restoreSession, clearSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider.');
  return context;
}
