"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  BarChart3,
  Database,
  LayoutGrid,
  Search,
  Trash2,
  TrendingUp,
  Upload,
} from "lucide-react";
import { motion } from "motion/react";
import { CommandPalette } from "@/components/CommandPalette";
import { useLedger } from "@/components/LedgerContext";
import { UploadDrawer } from "@/components/UploadDrawer";
import { formatINR } from "@/lib/format";

const NAV_ITEMS = [
  { href: "/", label: "Overview", spec: "01", icon: LayoutGrid },
  { href: "/fees", label: "Hidden Fees", spec: "02", icon: BarChart3 },
  { href: "/inflation", label: "Inflation", spec: "03", icon: TrendingUp },
  { href: "/review", label: "Review Queue", spec: "04", icon: AlertTriangle },
] as const;

const ROUTE_TITLES: Record<string, string> = {
  "/": "TERMINAL / OVERVIEW & 3D TELEMETRY",
  "/fees": "TERMINAL / HIDDEN FEE X-RAY",
  "/inflation": "TERMINAL / PERSONAL INFLATION",
  "/review": "TERMINAL / RECONCILIATION QUEUE",
};

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    stats,
    orders,
    seeding,
    apiOnline,
    setUploadOpen,
    setCommandOpen,
    seedDemo,
    resetDemo,
  } = useLedger();

  const needsReviewCount = stats?.needs_review_count ?? 0;
  const routeSpec = ROUTE_TITLES[pathname] ?? "TERMINAL / WORKSPACE";

  return (
    <div className="flex min-h-screen flex-col lg:flex-row">
      {/* Left Architectural Rail (Desktop) */}
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-[#1e2230] bg-[#090b10] lg:flex">
        <div>
          <Link
            href="/"
            className="flex items-center justify-between border-b border-[#1e2230] px-5 py-4 focus:outline-none"
          >
            <div className="flex items-center gap-2.5">
              <span className="inline-block h-3.5 w-3.5 bg-[#FACC15] shadow-[0_0_12px_rgba(250,204,21,0.45)]" />
              <span className="font-mono text-sm font-bold tracking-wider text-zinc-100 uppercase">
                QUICK-XRAY
              </span>
            </div>
            <span className="border border-[#262c3d] bg-[#11141d] px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
              3D / DUCKDB
            </span>
          </Link>

          <div className="px-3 py-5">
            <p className="px-2 pb-2 font-mono text-[10px] font-semibold uppercase tracking-widest text-zinc-500">
              Telemetry Views
            </p>
            <nav aria-label="Sidebar navigation" className="space-y-1">
              {NAV_ITEMS.map((item) => {
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href);
                const Icon = item.icon;
                const isReview = item.href === "/review";

                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`relative flex items-center justify-between px-3 py-2.5 text-xs font-medium tracking-wide transition-colors ${
                      active
                        ? "bg-[#121622] text-white"
                        : "text-zinc-400 hover:bg-[#0e111a] hover:text-zinc-100"
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="rail-active-bar"
                        transition={{
                          type: "spring",
                          stiffness: 500,
                          damping: 38,
                        }}
                        className="absolute inset-y-0 left-0 w-[3px] bg-[#FACC15]"
                      />
                    )}
                    <span className="flex items-center gap-2.5">
                      <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
                      <span>{item.label}</span>
                    </span>
                    {isReview ? (
                      <span
                        className={`inline-flex min-w-[20px] items-center justify-center border px-1.5 py-0.5 font-mono text-[10px] tabular-nums leading-none ${
                          needsReviewCount > 0
                            ? "border-rose-500/50 bg-rose-500/15 font-semibold text-rose-400"
                            : "border-[#262c3d] bg-[#11141d] text-zinc-500"
                        }`}
                      >
                        {needsReviewCount}
                      </span>
                    ) : (
                      <span className="font-mono text-[10px] text-zinc-600">
                        {item.spec}
                      </span>
                    )}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="mx-3 border-t border-[#1e2230] pt-5">
            <p className="px-2 pb-2.5 font-mono text-[10px] font-semibold uppercase tracking-widest text-zinc-500">
              Ingestion &amp; Sandbox
            </p>
            <div className="space-y-2 px-2">
              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="flex w-full items-center justify-center gap-2 border border-zinc-100 bg-zinc-100 px-3 py-2 font-mono text-xs font-semibold uppercase tracking-wider text-zinc-950 transition-colors hover:bg-white"
              >
                <Upload className="h-3.5 w-3.5" />
                Upload PDFs
              </button>
              <button
                type="button"
                disabled={seeding}
                onClick={() => void seedDemo()}
                className="flex w-full items-center justify-center gap-2 border border-[#262c3d] bg-[#11141d] px-3 py-1.5 font-mono text-[11px] uppercase tracking-wider text-zinc-200 transition-colors hover:border-zinc-400 disabled:opacity-50"
              >
                <Database className="h-3.5 w-3.5" />
                {seeding ? "Loading..." : "Load Sample Data"}
              </button>
              {orders.length > 0 && (
                <button
                  type="button"
                  disabled={seeding}
                  onClick={() => void resetDemo()}
                  className="flex w-full items-center justify-center gap-2 border border-[#1e2230] bg-transparent px-3 py-1.5 font-mono text-[11px] uppercase tracking-wider text-zinc-500 transition-colors hover:border-rose-500/60 hover:text-rose-400 disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear Ledger
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Live Telemetry Pulse Footer */}
        <div className="border-t border-[#1e2230] bg-[#07080c] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] uppercase tracking-widest text-zinc-500">
              Engine Link
            </span>
            <span
              className={`inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider ${
                apiOnline
                  ? "text-emerald-400"
                  : apiOnline === false
                  ? "text-rose-400"
                  : "text-zinc-500"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 ${
                  apiOnline
                    ? "bg-emerald-400 animate-pulse"
                    : apiOnline === false
                    ? "bg-rose-500"
                    : "bg-zinc-500"
                }`}
              />
              {apiOnline ? "Live" : apiOnline === false ? "Offline" : "Sync"}
            </span>
          </div>

          <div className="border border-[#1e2230] bg-[#0c0e14] p-3">
            <div className="flex justify-between font-mono text-[10px] uppercase text-zinc-500">
              <span>Fee Drain</span>
              <span className="font-semibold text-rose-400 tabular-nums">
                {stats ? `${stats.hidden_fee_pct.toFixed(1)}%` : "0.0%"}
              </span>
            </div>
            <div className="mt-1.5 h-1.5 w-full bg-[#1a1f2e]">
              <div
                className="h-full bg-rose-500 transition-all duration-300"
                style={{
                  width: `${Math.min(100, stats?.hidden_fee_pct ?? 0)}%`,
                }}
              />
            </div>
            <div className="mt-2.5 flex justify-between font-mono text-[11px] text-zinc-300 tabular-nums">
              <span>{stats?.total_orders ?? 0} orders</span>
              <span>{stats ? formatINR(stats.total_spend) : "₹0.00"}</span>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Utility Bar */}
        <header className="sticky top-0 z-30 border-b border-[#1e2230] bg-[#090b10]/95 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
            <div className="flex items-center gap-3">
              <Link
                href="/"
                className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-zinc-100 lg:hidden"
              >
                <span className="inline-block h-3 w-3 bg-[#FACC15]" />
                QUICK-XRAY
              </Link>
              <span className="hidden font-mono text-[11px] uppercase tracking-widest text-zinc-400 lg:inline">
                {routeSpec}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setCommandOpen(true)}
                className="inline-flex items-center gap-2 border border-[#262c3d] bg-[#11141d] px-3 py-1.5 font-mono text-xs text-zinc-300 transition-colors hover:border-zinc-400 hover:text-white"
              >
                <Search className="h-3.5 w-3.5 text-zinc-400" />
                <span className="hidden sm:inline">Command Palette</span>
                <kbd className="border border-[#2e354a] bg-[#090b10] px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                  Ctrl+K
                </kbd>
              </button>

              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="inline-flex items-center gap-1.5 border border-zinc-100 bg-zinc-100 px-3 py-1.5 font-mono text-xs font-semibold uppercase tracking-wider text-zinc-950 hover:bg-white lg:hidden"
              >
                <Upload className="h-3.5 w-3.5" />
                Upload
              </button>
            </div>
          </div>

          {/* Mobile Horizontal Nav */}
          <nav
            aria-label="Mobile navigation"
            className="flex overflow-x-auto border-t border-[#1e2230] lg:hidden"
          >
            {NAV_ITEMS.map((item) => {
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              const Icon = item.icon;
              const isReview = item.href === "/review";

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-1.5 border-b-2 px-3.5 py-2.5 font-mono text-[11px] uppercase tracking-wider whitespace-nowrap ${
                    active
                      ? "border-[#FACC15] bg-[#11141d] font-semibold text-white"
                      : "border-transparent text-zinc-400"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                  {isReview && (
                    <span className="border border-[#262c3d] bg-[#090b10] px-1 font-mono text-[10px] tabular-nums">
                      {needsReviewCount}
                    </span>
                  )}
                </Link>
              );
            })}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-[1320px] flex-1 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>

      <UploadDrawer />
      <CommandPalette />
    </div>
  );
}
