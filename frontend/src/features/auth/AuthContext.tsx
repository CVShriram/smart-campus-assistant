import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { apiClient } from '../../lib/apiClient';
import { clearToken, getToken, setToken } from '../../lib/storage';
import type { AuthResponse, LoginRequest, RegisterRequest, User } from './authTypes';
import { ApiError } from '../../lib/errors';

type AuthState = {
  token: string | null;
  user: User | null;
  loading: boolean;
  error: string | null;
  login: (payload: LoginRequest) => Promise<void>;
  register: (payload: RegisterRequest) => Promise<void>;
  logout: () => void;
  refreshMe: () => Promise<void>;
  clearError: () => void;
  handleUnauthorized: () => void;
};

const AuthContext = createContext<AuthState | null>(null);

function normalizeUser(raw: unknown, fallback?: Partial<User>): User {
  const r = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>;
  const profile = (r.profile && typeof r.profile === 'object' ? r.profile : {}) as Record<string, unknown>;
  const skills = Array.isArray(r.skills) ? r.skills as string[] : Array.isArray(profile.skills) ? profile.skills as string[] : fallback?.skills || [];
  const interests = Array.isArray(r.interests) ? r.interests as string[] : Array.isArray(profile.interests) ? profile.interests as string[] : fallback?.interests || [];
  return {
    id: String(r.id || r.user_id || fallback?.id || ''),
    name: String(r.name || profile.name || fallback?.name || 'Student'),
    email: String(r.email || fallback?.email || ''),
    year: (r.year as string) || (profile.year as string) || fallback?.year || null,
    department: (r.department as string) || (profile.department as string) || fallback?.department || null,
    skills: skills.filter((s): s is string => typeof s === 'string'),
    interests: interests.filter((s): s is string => typeof s === 'string'),
  };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => getToken());
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(!!getToken());
  const [error, setError] = useState<string | null>(null);

  const logout = useCallback(() => {
    clearToken();
    setTokenState(null);
    setUser(null);
    setError(null);
  }, []);

  const handleUnauthorized = useCallback(() => {
    clearToken();
    setTokenState(null);
    setUser(null);
    setError('Session expired. Please sign in.');
  }, []);

  const refreshMe = useCallback(async () => {
    const t = getToken();
    if (!t) { setUser(null); setLoading(false); return; }
    try {
      const me = await apiClient<unknown>('/api/me', { token: t });
      setUser(normalizeUser(me));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        handleUnauthorized();
      } else {
        // keep token but surface no hard failure; dashboard may still load
        console.error('Failed to refresh profile', err);
      }
    } finally {
      setLoading(false);
    }
  }, [handleUnauthorized]);

  useEffect(() => { void refreshMe(); }, [refreshMe]);

  const login = useCallback(async (payload: LoginRequest) => {
    setError(null);
    const res = await apiClient<AuthResponse>('/api/auth/login', { method: 'POST', body: payload });
    const t = res.access_token;
    if (!t) throw new ApiError(0, 'BAD_RESPONSE', 'Login succeeded but no token was returned.');
    setToken(t);
    setTokenState(t);
    if (res.user) setUser(normalizeUser(res.user, { email: payload.email }));
    else {
      try {
        const me = await apiClient<unknown>('/api/me', { token: t });
        setUser(normalizeUser(me, { email: payload.email }));
      } catch { setUser(normalizeUser({}, { email: payload.email, name: payload.email.split('@')[0] })); }
    }
  }, []);

  const register = useCallback(async (payload: RegisterRequest) => {
    setError(null);
    const res = await apiClient<AuthResponse>('/api/auth/register', { method: 'POST', body: payload });
    const t = res.access_token;
    if (!t) throw new ApiError(0, 'BAD_RESPONSE', 'Registration succeeded but no token was returned.');
    setToken(t);
    setTokenState(t);
    if (res.user) setUser(normalizeUser(res.user, payload));
    else {
      try {
        const me = await apiClient<unknown>('/api/me', { token: t });
        setUser(normalizeUser(me, payload));
      } catch { setUser(normalizeUser({}, payload)); }
    }
  }, []);

  const value = useMemo<AuthState>(() => ({ token, user, loading, error, login, register, logout, refreshMe, clearError: () => setError(null), handleUnauthorized }), [token, user, loading, error, login, register, logout, refreshMe, handleUnauthorized]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}


