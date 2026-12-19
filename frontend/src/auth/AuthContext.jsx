import React, { createContext, useState, useEffect, useCallback } from 'react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export const AuthContext = createContext({
  user: null,
  token: null,
  isLoading: true,
  isWakingServer: false,
  isAuthenticated: false,
  loginWithGoogle: async () => {},
  login: async () => {},
  register: async () => {},
  refreshAccessToken: async () => null,
  logout: async () => {},
});

function extractApiError(errorData, status, fallback) {
  if (status === 502 || status === 503 || status === 504) {
    return 'Backend server is starting up. Please wait a few seconds and try again.';
  }
  const detail = errorData?.detail;
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => item?.msg || '')
      .filter(Boolean)
      .join(', ') || fallback;
  }
  return fallback;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('access_token'));
  const [isLoading, setIsLoading] = useState(true);
  const [isWakingServer, setIsWakingServer] = useState(false);

  const persistSession = useCallback((data) => {
    const { access_token, refresh_token, user: userData } = data;
    if (access_token) {
      setToken(access_token);
      localStorage.setItem('access_token', access_token);
    }
    if (refresh_token) {
      localStorage.setItem('refresh_token', refresh_token);
    }
    if (userData) {
      setUser(userData);
    }
    return userData;
  }, []);

  const clearSession = useCallback(() => {
    setUser(null);
    setToken(null);
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
  }, []);

  const refreshAccessToken = useCallback(async () => {
    try {
      const storedRefresh = localStorage.getItem('refresh_token');
      const res = await fetch(`${API_BASE_URL}/api/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ refresh_token: storedRefresh || null }),
      });

      if (!res.ok) {
        clearSession();
        return null;
      }

      const data = await res.json();
      persistSession(data);
      return data.access_token || null;
    } catch {
      return null;
    }
  }, [clearSession, persistSession]);

  const fetchCurrentUser = useCallback(async (jwtToken) => {
    try {
      const headers = { 'Content-Type': 'application/json' };
      const authToken = jwtToken || localStorage.getItem('access_token');
      if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
      }

      const res = await fetch(`${API_BASE_URL}/api/auth/me`, {
        method: 'GET',
        headers,
        credentials: 'include',
      });

      if (res.ok) {
        const userData = await res.json();
        setUser(userData);
        return true;
      }

      if (res.status === 401 && localStorage.getItem('refresh_token')) {
        const refreshed = await refreshAccessToken();
        if (refreshed) {
          return true;
        }
      }

      clearSession();
      return false;
    } catch (err) {
      console.error('Failed to verify user session:', err);
      setUser(null);
      return false;
    } finally {
      setIsLoading(false);
    }
  }, [clearSession, refreshAccessToken]);

  useEffect(() => {
    const initialToken = localStorage.getItem('access_token');
    fetchCurrentUser(initialToken);
  }, [fetchCurrentUser]);

  const submitAuthRequest = async (endpoint, bodyPayload, fallbackErr, shouldPersist = true) => {
    setIsLoading(true);
    try {
      const doRequest = () =>
        fetch(`${API_BASE_URL}${endpoint}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'include',
          body: JSON.stringify(bodyPayload),
        });

      let res;
      try {
        res = await doRequest();
      } catch {
        setIsWakingServer(true);
        await fetch(`${API_BASE_URL}/health`).catch(() => {});
        res = await doRequest();
      } finally {
        setIsWakingServer(false);
      }

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(extractApiError(errorData, res.status, fallbackErr));
      }

      const data = await res.json();
      return shouldPersist ? persistSession(data) : data;
    } catch (err) {
      if (err?.name === 'TypeError') {
        throw new Error('Backend server is starting up. Please wait a moment and try again.');
      }
      throw err;
    } finally {
      setIsLoading(false);
    }
  };

  const loginWithGoogle = (credential) =>
    submitAuthRequest('/api/auth/google', { credential }, 'Google authentication failed.', true);

  const login = (email, password) =>
    submitAuthRequest('/api/auth/login', { email, password }, 'Invalid email or password.', true);

  const register = (name, email, password) =>
    submitAuthRequest('/api/auth/register', { name, email, password }, 'Registration failed. Please try again.', false);

  const logout = async () => {
    setIsLoading(true);
    try {
      await fetch(`${API_BASE_URL}/api/auth/logout`, {
        method: 'POST',
        credentials: 'include',
      }).catch(() => {});
    } finally {
      clearSession();
      setIsLoading(false);
    }
  };

  const value = {
    user,
    token,
    isLoading,
    isWakingServer,
    isAuthenticated: Boolean(user),
    loginWithGoogle,
    login,
    register,
    refreshAccessToken,
    logout,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}
