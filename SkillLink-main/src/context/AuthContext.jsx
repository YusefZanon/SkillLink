import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, refreshSession, setAccessToken, setSessionExpiredHandler } from '../services/api';
import { mapUser } from '../utils/format';

const AuthContext = createContext(null);

export function homePathFor(role) {
  if (role === 'client') return '/client-dashboard';
  if (role === 'admin') return '/admin';
  return '/dashboard';
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // 'loading' while the saved session is being restored, then 'authenticated' or 'anonymous'.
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

  useEffect(() => {
    setSessionExpiredHandler(clearSession);
    refreshSession().then(applySession).catch(clearSession);
  }, [applySession, clearSession]);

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

  const reloadUser = useCallback(async () => {
    const fresh = await api.get('/auth/me');
    setUser(mapUser(fresh));
    return fresh;
  }, []);

  const value = useMemo(
    () => ({ user, status, login, register, logout, reloadUser, setUser, forceLogout: clearSession }),
    [user, status, login, register, logout, reloadUser, clearSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider.');
  return context;
}
