"use client";

import { useEffect, useState } from "react";
import { api, getPersonaCache, getToken, setPersonaCache, setToken } from "@/lib/api";
import type { Persona } from "@/lib/types";

const ROLE_COLORS: Record<string, string> = {
  intern: "bg-ink-700 text-ink-200",
  engineer: "bg-accent-600/30 text-accent-500",
  manager: "bg-amber-600/30 text-amber-400",
  exec: "bg-emerald-600/30 text-emerald-400",
  admin: "bg-red-600/30 text-red-400",
};

export function PersonaSwitcher() {
  const [personas, setPersonas] = useState<Persona[] | null>(null);
  const [activeEmail, setActiveEmail] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const cached = getPersonaCache();
    if (cached) setPersonas(cached);
    api
      .listPersonas()
      .then((p) => {
        setPersonas(p);
        setPersonaCache(p);
      })
      .catch((e) => setErr(String(e)));
    const tok = getToken();
    if (tok) setActiveEmail(tok.email);
  }, []);

  async function activate(email: string) {
    setLoading(true);
    setErr(null);
    try {
      const tok = await api.loginPersona(email);
      setToken(tok);
      setActiveEmail(tok.email);
      window.location.reload();
    } catch (e) {
      setErr(String(e));
    } finally {
      setLoading(false);
    }
  }

  if (!personas) {
    return (
      <span className="text-xs text-ink-400">
        {err ? "backend offline" : "loading personas…"}
      </span>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <label className="text-xs text-ink-400">persona</label>
      <select
        className="rounded-md border border-ink-600 bg-ink-800 px-2 py-1 text-xs text-ink-100"
        value={activeEmail ?? ""}
        onChange={(e) => activate(e.target.value)}
        disabled={loading}
      >
        <option value="" disabled>
          select…
        </option>
        {personas.map((p) => (
          <option key={p.email} value={p.email}>
            {p.name} · {p.role}
          </option>
        ))}
      </select>
      {activeEmail && (
        <span
          className={
            "rounded px-2 py-0.5 text-[10px] uppercase tracking-wide " +
            (ROLE_COLORS[
              personas.find((p) => p.email === activeEmail)?.role ?? "engineer"
            ] ?? "bg-ink-700 text-ink-200")
          }
        >
          {personas.find((p) => p.email === activeEmail)?.role ?? ""}
        </span>
      )}
    </div>
  );
}
