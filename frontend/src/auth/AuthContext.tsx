import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { api, errorDetail, type Role, type UserPublic } from "../api/client";

export interface AuthState {
  user: UserPublic | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<string | null>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

export const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const { data, error } = await api.GET("/api/auth/me");
    setUser(error ? null : (data as UserPublic));
    setLoading(false);
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(
    async (email: string, password: string): Promise<string | null> => {
      const { data, error, response } = await api.POST("/api/auth/login", {
        body: { email, password },
      });
      if (error) {
        return await errorDetail(response, error);
      }
      setUser(data as UserPublic);
      return null;
    },
    [],
  );

  const logout = useCallback(async () => {
    await api.POST("/api/auth/logout", {});
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

/** Convenience roles for UI display — the server remains the enforcer. */
export function roleLabel(role: Role): string {
  switch (role) {
    case "super_admin":
      return "Super Admin";
    case "team_leader":
      return "Team Leader";
    case "team_member":
      return "Team Member";
  }
}
