"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  LayoutGrid,
  TrendingUp,
} from "lucide-react";
import { fetchOverviewStats } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutGrid },
  { href: "/fees", label: "Hidden Fees", icon: BarChart3 },
  { href: "/inflation", label: "Inflation", icon: TrendingUp },
  { href: "/review", label: "Review Queue", icon: AlertTriangle },
] as const;

export function TopNav() {
  const pathname = usePathname();
  const [needsReviewCount, setNeedsReviewCount] = useState<number>(0);

  const loadCount = useCallback(async () => {
    try {
      const stats = await fetchOverviewStats();
      setNeedsReviewCount(stats.needs_review_count);
    } catch {
      // Backend may be offline during static inspection; keep 0
    }
  }, []);

  useEffect(() => {
    void loadCount();
    const handler = () => {
      void loadCount();
    };
    window.addEventListener("quickxray:refresh", handler);
    return () => window.removeEventListener("quickxray:refresh", handler);
  }, [loadCount, pathname]);

  return (
    <header className="sticky top-0 z-30 border-b border-zinc-200 bg-white">
      <div className="mx-auto flex max-w-[1360px] flex-wrap items-center justify-between gap-4 px-4 sm:px-6">
        <Link
          href="/"
          className="flex items-center gap-3 py-3.5 text-zinc-950 focus:outline-none"
        >
          <span className="inline-block h-3.5 w-3.5 bg-zinc-950" />
          <span className="font-mono text-sm font-semibold tracking-wider uppercase">
            QUICK-XRAY
          </span>
          <span className="hidden border-l border-zinc-300 pl-3 font-mono text-[11px] uppercase tracking-widest text-zinc-500 sm:inline">
            Quick-Commerce Ledger
          </span>
        </Link>

        <nav
          aria-label="Primary navigation"
          className="flex items-stretch overflow-x-auto"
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
                className={`flex items-center gap-2 border-b-2 px-3.5 py-3.5 text-xs font-medium uppercase tracking-wider transition-colors whitespace-nowrap ${
                  active
                    ? "border-zinc-950 text-zinc-950 bg-zinc-50"
                    : "border-transparent text-zinc-600 hover:text-zinc-950 hover:bg-zinc-50"
                }`}
              >
                <Icon className="h-3.5 w-3.5" strokeWidth={1.75} />
                <span>{item.label}</span>
                {isReview && (
                  <span
                    className={`ml-1 inline-flex min-w-[20px] items-center justify-center border px-1.5 py-0.5 font-mono text-[11px] tabular-nums leading-none ${
                      needsReviewCount > 0
                        ? "border-red-300 bg-red-50 text-red-700 font-semibold"
                        : "border-zinc-200 bg-zinc-100 text-zinc-600"
                    }`}
                  >
                    {needsReviewCount}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
