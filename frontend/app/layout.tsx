import type { Metadata } from "next";
import "./globals.css";
import { Topnav } from "@/components/Topnav";

export const metadata: Metadata = {
  title: "agent-context-layer",
  description:
    "Context layer between frontier models and real organizational workflows.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-ink-900 text-ink-100 font-sans">
        <Topnav />
        <main className="mx-auto max-w-6xl px-6 py-10">{children}</main>
      </body>
    </html>
  );
}
