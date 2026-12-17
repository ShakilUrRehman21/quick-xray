"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  BarChart3,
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

const NAV_ITEMS = [
  { href: "/", label: "Overview", spec: "01", icon: LayoutGrid },
  { href: "/fees", label: "Extra Fees", spec: "02", icon: BarChart3 },
  { href: "/inflation", label: "Price Changes", spec: "03", icon: TrendingUp },
  { href: "/review", label: "Needs Review", spec: "04", icon: AlertTriangle },
] as const;

const ROUTE_TITLES: Record<string, string> = {
  "/": "Overview",
  "/fees": "Extra Fees",
  "/inflation": "Price Changes",
  "/review": "Needs Review",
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
              LOCAL
            </span>
          </Link>

          <div className="px-3 py-5">
            <p className="px-2 pb-2 font-mono text-[10px] font-semibold uppercase tracking-widest text-[#78716c]">
              Menu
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
                    ) : null}
                  </Link>
                );
              })}
            </nav>
          </div>

        </div>

        {/* Minimal Connection Status Footer */}
        <div className="border-t border-[#e4ddd0] bg-[#faf8f4] px-4 py-3">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[10px] uppercase tracking-widest text-[#78716c]">
              Backend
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
                    ? "bg-[#047857]"
                    : apiOnline === false
                    ? "bg-[#C2410C]"
                    : "bg-[#78716c]"
                }`}
              />
              {apiOnline
                ? "Connected"
                : apiOnline === false
                ? "Offline"
                : "Checking"}
            </span>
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
                className="inline-flex items-center gap-2 border border-[#e4ddd0] bg-[#faf8f4] px-2.5 py-1.5 font-mono text-xs text-[#78716c] transition-colors hover:border-[#181615] hover:text-[#181615]"
              >
                <Search className="h-3.5 w-3.5 text-[#78716c]" />
                <span className="hidden sm:inline">Search</span>
                <kbd className="border border-[#e4ddd0] bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#78716c]">
                  Ctrl+K
                </kbd>
              </button>

              {orders.length > 0 && (
                <button
                  type="button"
                  disabled={seeding}
                  title="Clear all receipts"
                  onClick={() => void resetDemo()}
                  className="inline-flex items-center gap-1.5 border border-[#e4ddd0] bg-white px-2.5 py-1.5 font-mono text-xs uppercase tracking-wider text-[#78716c] transition-colors hover:border-[#C2410C] hover:text-[#C2410C] disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Reset</span>
                </button>
              )}

              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="inline-flex items-center gap-1.5 border border-[#047857] bg-[#047857] px-3 py-1.5 font-mono text-xs font-semibold uppercase tracking-wider text-white transition-colors hover:bg-[#065f46]"
              >
                <Upload className="h-3.5 w-3.5" />
                Upload PDFs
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
