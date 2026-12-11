import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type Analysis } from "@/api";

type Theme = "dark" | "light";

interface AppState {
  analyses: Analysis[];
  refresh: () => Promise<void>;
  signedIn: boolean | null; // null while checking
  signInOpen: boolean;
  setSignInOpen: (open: boolean) => void;
  theme: Theme;
  toggleTheme: () => void;
}

const Ctx = createContext<AppState | null>(null);

function initialTheme(): Theme {
  return (localStorage.getItem("codeplag-theme") as Theme | null) ?? "dark";
}

// The analysis list feeds both the sidebar ("Recent analyses") and the pages; it is polled while any
// analysis is still queued or running, so the sidebar status dots update on their own.
export function AppStateProvider({ children }: { children: ReactNode }) {
  const [analyses, setAnalyses] = useState<Analysis[]>([]);
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  const [signInOpen, setSignInOpen] = useState(false);
  const [theme, setTheme] = useState<Theme>(initialTheme);

  const refresh = useCallback(async () => {
    try {
      setAnalyses(await api<Analysis[]>("/analyses"));
      setSignedIn(true);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setSignedIn(false);
        setAnalyses([]);
      }
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    if (!analyses.some((a) => a.status === "queued" || a.status === "running")) return;
    const t = window.setTimeout(refresh, 2000);
    return () => window.clearTimeout(t);
  }, [analyses, refresh]);
  useEffect(() => { if (signedIn === false) setSignInOpen(true); }, [signedIn]);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    localStorage.setItem("codeplag-theme", theme);
  }, [theme]);

  return (
    <Ctx.Provider value={{ analyses, refresh, signedIn, signInOpen, setSignInOpen, theme,
      toggleTheme: () => setTheme((t) => (t === "dark" ? "light" : "dark")) }}>
      {children}
    </Ctx.Provider>
  );
}

export function useAppState(): AppState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAppState outside AppStateProvider");
  return ctx;
}
