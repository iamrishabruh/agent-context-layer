import type { ReactNode } from "react";

export function Card({
  title,
  subtitle,
  children,
  right,
}: {
  title?: string;
  subtitle?: string;
  children: ReactNode;
  right?: ReactNode;
}) {
  return (
    <section className="rounded-lg border border-ink-800 bg-ink-900/60 p-5">
      {(title || right) && (
        <header className="mb-3 flex items-center justify-between">
          <div>
            {title && (
              <h2 className="text-sm font-medium uppercase tracking-wide text-ink-200">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="text-xs text-ink-400">{subtitle}</p>
            )}
          </div>
          {right}
        </header>
      )}
      {children}
    </section>
  );
}
