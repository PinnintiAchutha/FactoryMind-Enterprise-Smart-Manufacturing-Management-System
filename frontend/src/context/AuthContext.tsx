import React, { createContext, useContext, useEffect, useState } from "react";
import { apiRequest, clearTokens, getAccessToken, setTokens } from "../api/client";
import type { TokenResponse, User } from "../types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (payload: { username: string; email: string; full_name: string; password: string }) => Promise<void>;
  logout: () => void;
  hasPermission: (code: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      setLoading(false);
      return;
    }
    apiRequest<User>("/auth/me")
      .then((u) => setUser(u))
      .catch(() => clearTokens())
      .finally(() => setLoading(false));
  }, []);

  const login = async (username: string, password: string) => {
    const data = await apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setTokens(data.access_token, data.refresh_token);
    setUser(data.user);
  };

  const register = async (payload: { username: string; email: string; full_name: string; password: string }) => {
    await apiRequest<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    await login(payload.username, payload.password);
  };

  const logout = () => {
    clearTokens();
    setUser(null);
  };

  const hasPermission = (code: string) => {
    if (!user) return false;
    if (user.role_name === "super_admin") return true;
    return user.permissions.includes(code);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, hasPermission }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
