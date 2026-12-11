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
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-[#e4ddd0] bg-white lg:flex">
        <div>
          <Link
            href="/"
            className="flex items-center justify-between border-b border-[#e4ddd0] px-5 py-4 focus:outline-none"
          >
            <div className="flex items-center gap-2.5">
              <span className="inline-block h-3.5 w-3.5 bg-[#047857]" />
              <span className="font-mono text-sm font-bold tracking-wider text-[#181615] uppercase">
                QUICK-XRAY
              </span>
            </div>
            <span className="border border-[#e4ddd0] bg-[#faf8f4] px-1.5 py-0.5 font-mono text-[10px] text-[#78716c]">
              3D / DUCKDB
            </span>
          </Link>

          <div className="px-3 py-5">
            <p className="px-2 pb-2 font-mono text-[10px] font-semibold uppercase tracking-widest text-[#78716c]">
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
                        ? "bg-[#f2ede4] text-[#181615]"
                        : "text-[#78716c] hover:bg-[#faf8f4] hover:text-[#181615]"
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
                        className="absolute inset-y-0 left-0 w-[3px] bg-[#047857]"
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
                            ? "border-[#C2410C]/40 bg-[#C2410C]/10 font-semibold text-[#C2410C]"
                            : "border-[#e4ddd0] bg-[#faf8f4] text-[#78716c]"
                        }`}
                      >
                        {needsReviewCount}
                      </span>
                    ) : (
                      <span className="font-mono text-[10px] text-[#78716c]">
                        {item.spec}
                      </span>
                    )}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="mx-3 border-t border-[#e4ddd0] pt-5">
            <p className="px-2 pb-2.5 font-mono text-[10px] font-semibold uppercase tracking-widest text-[#78716c]">
              Ingestion &amp; Sandbox
            </p>
            <div className="space-y-2 px-2">
              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="flex w-full items-center justify-center gap-2 border border-[#047857] bg-[#047857] px-3 py-2 font-mono text-xs font-semibold uppercase tracking-wider text-white transition-colors hover:bg-[#065f46]"
              >
                <Upload className="h-3.5 w-3.5" />
                Upload PDFs
              </button>
              <button
                type="button"
                disabled={seeding}
                onClick={() => void seedDemo()}
                className="flex w-full items-center justify-center gap-2 border border-[#e4ddd0] bg-[#faf8f4] px-3 py-1.5 font-mono text-[11px] uppercase tracking-wider text-[#181615] transition-colors hover:border-[#181615] disabled:opacity-50"
              >
                <Database className="h-3.5 w-3.5 text-[#047857]" />
                {seeding ? "Loading..." : "Load Sample Data"}
              </button>
              {orders.length > 0 && (
                <button
                  type="button"
                  disabled={seeding}
                  onClick={() => void resetDemo()}
                  className="flex w-full items-center justify-center gap-2 border border-[#e4ddd0] bg-transparent px-3 py-1.5 font-mono text-[11px] uppercase tracking-wider text-[#78716c] transition-colors hover:border-[#C2410C] hover:text-[#C2410C] disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear Ledger
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Live Telemetry Pulse Footer */}
        <div className="border-t border-[#e4ddd0] bg-[#faf8f4] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] uppercase tracking-widest text-[#78716c]">
              Engine Link
            </span>
            <span
              className={`inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider ${
                apiOnline
                  ? "text-[#047857]"
                  : apiOnline === false
                  ? "text-[#C2410C]"
                  : "text-[#78716c]"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 ${
                  apiOnline
                    ? "bg-[#047857] animate-pulse"
                    : apiOnline === false
                    ? "bg-[#C2410C]"
                    : "bg-[#78716c]"
                }`}
              />
              {apiOnline ? "Live" : apiOnline === false ? "Offline" : "Sync"}
            </span>
          </div>

          <div className="border border-[#e4ddd0] bg-white p-3">
            <div className="flex justify-between font-mono text-[10px] uppercase text-[#78716c]">
              <span>Fee Drain</span>
              <span className="font-semibold text-[#C2410C] tabular-nums">
                {stats ? `${stats.hidden_fee_pct.toFixed(1)}%` : "0.0%"}
              </span>
            </div>
            <div className="mt-1.5 h-1.5 w-full bg-[#f2ede4]">
              <div
                className="h-full bg-[#C2410C] transition-all duration-300"
                style={{
                  width: `${Math.min(100, stats?.hidden_fee_pct ?? 0)}%`,
                }}
              />
            </div>
            <div className="mt-2.5 flex justify-between font-mono text-[11px] text-[#181615] tabular-nums">
              <span>{stats?.total_orders ?? 0} orders</span>
              <span>{stats ? formatINR(stats.total_spend) : "₹0.00"}</span>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Utility Bar */}
        <header className="sticky top-0 z-30 border-b border-[#e4ddd0] bg-white/95 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
            <div className="flex items-center gap-3">
              <Link
                href="/"
                className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-[#181615] lg:hidden"
              >
                <span className="inline-block h-3 w-3 bg-[#047857]" />
                QUICK-XRAY
              </Link>
              <span className="hidden font-mono text-[11px] uppercase tracking-widest text-[#78716c] lg:inline">
                {routeSpec}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setCommandOpen(true)}
                className="inline-flex items-center gap-2 border border-[#e4ddd0] bg-[#faf8f4] px-3 py-1.5 font-mono text-xs text-[#78716c] transition-colors hover:border-[#181615] hover:text-[#181615]"
              >
                <Search className="h-3.5 w-3.5 text-[#78716c]" />
                <span className="hidden sm:inline">Command Palette</span>
                <kbd className="border border-[#e4ddd0] bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#78716c]">
                  Ctrl+K
                </kbd>
              </button>

              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="inline-flex items-center gap-1.5 border border-[#047857] bg-[#047857] px-3 py-1.5 font-mono text-xs font-semibold uppercase tracking-wider text-white hover:bg-[#065f46] lg:hidden"
              >
                <Upload className="h-3.5 w-3.5" />
                Upload
              </button>
            </div>
          </div>

          {/* Mobile Horizontal Nav */}
          <nav
            aria-label="Mobile navigation"
            className="flex overflow-x-auto border-t border-[#e4ddd0] lg:hidden"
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
                      ? "border-[#047857] bg-[#f2ede4] font-semibold text-[#181615]"
                      : "border-transparent text-[#78716c]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                  {isReview && (
                    <span className="border border-[#e4ddd0] bg-white px-1 font-mono text-[10px] tabular-nums">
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
