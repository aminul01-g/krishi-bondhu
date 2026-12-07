import { createContext, useContext, useState, useEffect } from 'react';
import { getMe } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('kb_auth_token'));
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) { setLoading(false); return; }
    const ctrl = new AbortController();
    getMe(ctrl.signal)
      .then(setUser)
      .catch((err) => {
        // Only a definitive auth rejection ends the session. Transient failures
        // (aborted/duplicated dev requests, network hiccups, 5xx) must NOT
        // permanently clear an otherwise-valid token — otherwise a simple
        // page reload can silently log the user out.
        if (err?.status === 401 || err?.status === 403) {
          localStorage.removeItem('kb_auth_token');
          setToken(null);
        } else {
          console.warn('Session check failed transiently; keeping token for retry on next navigation.', err);
        }
      })
      .finally(() => setLoading(false));
    return () => ctrl.abort();
  }, [token]);

  useEffect(() => {
    const handleStorage = (event) => {
      if (event.key === 'kb_auth_token') {
        if (!event.newValue) {
          setToken(null);
          setUser(null);
        } else {
          setToken(event.newValue);
        }
      }
    };

    const handleUnauthorized = () => {
      localStorage.removeItem('kb_auth_token');
      setToken(null);
      setUser(null);
    };

    window.addEventListener('storage', handleStorage);
    window.addEventListener('kb_auth_unauthorized', handleUnauthorized);

    return () => {
      window.removeEventListener('storage', handleStorage);
      window.removeEventListener('kb_auth_unauthorized', handleUnauthorized);
    };
  }, []);

  const loginUser = (accessToken) => {
    // A workspace selection from a previous account must never leak into
    // this session (the studio would 404 on every call).
    localStorage.removeItem('kb_studio_workspace');
    localStorage.setItem('kb_auth_token', accessToken);
    setToken(accessToken);
  };

  const logout = () => {
    localStorage.removeItem('kb_auth_token');
    localStorage.removeItem('kb_studio_workspace');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, loginUser, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

// Contexts intentionally co-locate their provider and hook.
// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(AuthContext);
