import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';

const AuthContext = createContext(null);

const TOKEN_KEY = 'forensic_token';
const USER_KEY = 'forensic_user';
const PREFS_KEY = 'forensic_preferences';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [loading, setLoading] = useState(true); // true while verifying session on mount

  const refreshUser = useCallback(async () => {
    const savedToken = localStorage.getItem(TOKEN_KEY);
    if (!savedToken) return null;
    try {
      const res = await fetch('http://127.0.0.1:5000/api/settings/profile', {
        headers: { Authorization: `Bearer ${savedToken}` },
      });
      const data = await res.json();
      if (data.success && data.user) {
        setUser(data.user);
        if (data.profile?.preferences) {
          localStorage.setItem(PREFS_KEY, JSON.stringify(data.profile.preferences));
        }
        return data.user;
      }
    } catch (e) {
      console.warn('Failed refreshing user context:', e);
    }
    return null;
  }, []);

  // Verify saved token with the backend on every page load/refresh
  useEffect(() => {
    const savedToken = localStorage.getItem(TOKEN_KEY);
    if (!savedToken) {
      setLoading(false);
      return;
    }

    // Validate token against /api/auth/me
    fetch('http://127.0.0.1:5000/api/auth/me', {
      headers: { Authorization: `Bearer ${savedToken}` },
    })
      .then((res) => {
        if (!res.ok) throw new Error('Session invalid');
        return res.json();
      })
      .then((data) => {
        if (data.success && data.user) {
          setUser(data.user);
          setToken(savedToken);
          if (data.user.preferences) {
            localStorage.setItem(PREFS_KEY, JSON.stringify(data.user.preferences));
          }
        } else {
          throw new Error('Invalid session response');
        }
      })
      .catch(() => {
        // Token invalid or backend unreachable → force logout
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(USER_KEY);
        localStorage.removeItem(PREFS_KEY);
        setUser(null);
        setToken(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (username, password) => {
    const res = await fetch('http://127.0.0.1:5000/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json();

    if (!res.ok || !data.success) {
      throw new Error(data.message || 'Authentication failed');
    }

    localStorage.setItem(TOKEN_KEY, data.token);
    localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    if (data.user.preferences) {
      localStorage.setItem(PREFS_KEY, JSON.stringify(data.user.preferences));
    }
    setToken(data.token);
    setUser(data.user);
    return data;
  }, []);

  const logout = useCallback(async () => {
    const savedToken = localStorage.getItem(TOKEN_KEY);
    if (savedToken) {
      // Best-effort server-side logout
      fetch('http://127.0.0.1:5000/api/auth/logout', {
        method: 'POST',
        headers: { Authorization: `Bearer ${savedToken}` },
      }).catch(() => {});
    }
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setUser(null);
    setToken(null);
  }, []);

  const isAuthenticated = Boolean(user && token);

  return (
    <AuthContext.Provider value={{ user, token, loading, isAuthenticated, login, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}
