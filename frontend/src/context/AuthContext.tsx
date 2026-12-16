import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import { AuthResponse } from '../types';

interface AuthContextValue {
  auth: AuthResponse | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<AuthResponse>;
  register: (payload: Record<string, unknown>) => Promise<AuthResponse>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [auth, setAuth] = useState<AuthResponse | null>(() => {
    const raw = localStorage.getItem('carebridge_auth');
    return raw ? JSON.parse(raw) : null;
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('carebridge_token');
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get<AuthResponse>('/api/auth/me')
      .then((res) => {
        setAuth(res.data);
        localStorage.setItem('carebridge_auth', JSON.stringify(res.data));
      })
      .catch(() => {
        localStorage.removeItem('carebridge_token');
        localStorage.removeItem('carebridge_auth');
        setAuth(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await api.post<AuthResponse>('/api/auth/login', { email, password });
    localStorage.setItem('carebridge_token', res.data.access_token);
    localStorage.setItem('carebridge_auth', JSON.stringify(res.data));
    setAuth(res.data);
    return res.data;
  };

  const register = async (payload: Record<string, unknown>) => {
    const res = await api.post<AuthResponse>('/api/auth/register', payload);
    localStorage.setItem('carebridge_token', res.data.access_token);
    localStorage.setItem('carebridge_auth', JSON.stringify(res.data));
    setAuth(res.data);
    return res.data;
  };

  const logout = () => {
    localStorage.removeItem('carebridge_token');
    localStorage.removeItem('carebridge_auth');
    setAuth(null);
  };

  return (
    <AuthContext.Provider value={{ auth, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
