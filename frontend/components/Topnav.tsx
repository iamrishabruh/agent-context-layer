"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { PersonaSwitcher } from "./PersonaSwitcher";

const NAV = [
  ["/dashboard", "Dashboard"],
  ["/sources", "Sources"],
  ["/context", "Context"],
  ["/agent", "Agent"],
  ["/approvals", "Approvals"],
  ["/audit", "Audit"],
  ["/policies", "Policies"],
] as const;

export function Topnav() {
  const pathname = usePathname() ?? "/";
  return (
    <header className="border-b border-ink-800 bg-ink-900/80 backdrop-blur sticky top-0 z-30">
      <div className="mx-auto flex max-w-6xl items-center gap-4 px-6 py-3">
        <Link href="/dashboard" className="font-mono text-sm tracking-tight text-ink-100">
          <span className="text-accent-500">/</span>agent-context-layer
        </Link>
        <nav className="flex flex-1 items-center gap-1 text-sm">
          {NAV.map(([href, label]) => {
            const active = pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={
                  "rounded-md px-3 py-1.5 transition " +
                  (active
                    ? "bg-ink-800 text-ink-50"
                    : "text-ink-400 hover:text-ink-100")
                }
              >
                {label}
              </Link>
            );
          })}
        </nav>
        <PersonaSwitcher />
      </div>
    </header>
  );
}
