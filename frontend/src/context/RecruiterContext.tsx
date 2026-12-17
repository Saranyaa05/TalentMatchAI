import React, { createContext, useContext, useState } from "react";

export interface RecruiterSession {
  name: string;
  email: string;
  role: string;
}

const STORAGE_KEY = "talentmatch_recruiter_session";

interface RecruiterContextValue {
  recruiter: RecruiterSession | null;
  signIn: (session: RecruiterSession) => void;
  signOut: () => void;
}

const RecruiterContext = createContext<RecruiterContextValue | undefined>(undefined);

function loadStoredSession(): RecruiterSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<RecruiterSession>;
    if (parsed.name && parsed.name.trim()) {
      return {
        name: parsed.name.trim(),
        email: (parsed.email || "").trim(),
        role: (parsed.role || "Recruiter").trim(),
      };
    }
    return null;
  } catch {
    return null;
  }
}

export const RecruiterProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [recruiter, setRecruiter] = useState<RecruiterSession | null>(() => loadStoredSession());

  const signIn = (session: RecruiterSession) => {
    const clean: RecruiterSession = {
      name: session.name.trim(),
      email: session.email.trim(),
      role: session.role.trim() || "Recruiter",
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(clean));
    setRecruiter(clean);
  };

  const signOut = () => {
    localStorage.removeItem(STORAGE_KEY);
    setRecruiter(null);
  };

  return (
    <RecruiterContext.Provider value={{ recruiter, signIn, signOut }}>
      {children}
    </RecruiterContext.Provider>
  );
};

export function useRecruiter(): RecruiterContextValue {
  const ctx = useContext(RecruiterContext);
  if (!ctx) {
    return {
      recruiter: { name: "Recruiter", email: "", role: "Recruiter" },
      signIn: () => {},
      signOut: () => {},
    };
  }
  return ctx;
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "RC";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export function getTimeGreeting(): string {
  const hr = new Date().getHours();
  if (hr < 12) return "Good morning";
  if (hr < 17) return "Good afternoon";
  return "Good evening";
}
