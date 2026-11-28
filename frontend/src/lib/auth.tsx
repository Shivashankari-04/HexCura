import { createContext, useContext, useState, type ReactNode } from "react";
import { api } from "./api";

export type User = { id: number; name: string; email: string; role: "clinician" | "care_coordinator" | "admin" | "patient"; patient_id?: number };
type Ctx = { user: User | null; login: (email: string, password: string) => Promise<string>; logout: () => void };

const AuthCtx = createContext<Ctx>(null as any);
export const useAuth = () => useContext(AuthCtx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => {
    try {
      return JSON.parse(localStorage.getItem("user") || "null");
    } catch {
      return null;
    }
  });
  const login = async (email: string, password: string): Promise<string> => {
    const r = await api("/auth/login", { body: { email, password } });
    localStorage.setItem("token", r.access_token);
    localStorage.setItem("user", JSON.stringify(r.user));
    setUser(r.user);
    return r.user.role as string;
  };
  const logout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    setUser(null);
  };
  return <AuthCtx.Provider value={{ user, login, logout }}>{children}</AuthCtx.Provider>;
}

export const roleLabel = (r: string) => ({ clinician: "Clinician", care_coordinator: "Care coordinator", admin: "Admin", patient: "Patient" } as any)[r] || r;

