"use client";

import { Fragment, useMemo, useState } from "react";
import Link from "next/link";
import {
  ChevronDown,
  ChevronRight,
  Database,
  RefreshCw,
  Search,
  Upload,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { useLedger } from "@/components/LedgerContext";
import { PerspectiveCard } from "@/components/PerspectiveCard";
import { PlatformBadge } from "@/components/PlatformBadge";
import { TelemetryStage3D } from "@/components/TelemetryStage3D";
import { formatINR, formatShortDate, PLATFORM_META } from "@/lib/format";
import type { Platform } from "@/lib/types";

type PlatformFilter = "all" | Platform;
type StatusFilter = "all" | "verified" | "review";
type SortKey = "newest" | "spend" | "fees";

const PLATFORM_BORDER_HOVER: Record<Platform, string> = {
  blinkit: "hover:border-l-[#FACC15]",
  zepto: "hover:border-l-[#C084FC]",
  swiggy: "hover:border-l-[#FB923C]",
};

export default function OverviewPage() {
  const {
    stats,
    orders,
    loading,
    seeding,
    error,
    setUploadOpen,
    refresh,
    seedDemo,
  } = useLedger();

  const [platformFilter, setPlatformFilter] = useState<PlatformFilter>("all");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [sortBy, setSortBy] = useState<SortKey>("newest");
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedOrderId, setExpandedOrderId] = useState<string | null>(null);

  const feeTotals = useMemo(() => {
    return orders.reduce(
      (acc, o) => ({
        handling: acc.handling + o.handling_fee,
        delivery: acc.delivery + o.delivery_fee,
        surge: acc.surge + o.surge_fee,
        discount: acc.discount + o.discount,
      }),
      { handling: 0, delivery: 0, surge: 0, discount: 0 }
    );
  }, [orders]);

  const platformBreakdown = useMemo(() => {
    const totalSpend = orders.reduce((acc, o) => acc + o.grand_total, 0);
    return (["blinkit", "zepto", "swiggy"] as const).map((plat) => {
      const pOrders = orders.filter((o) => o.platform === plat);
      const spend = pOrders.reduce((acc, o) => acc + o.grand_total, 0);
      const fees = pOrders.reduce(
        (acc, o) => acc + o.handling_fee + o.delivery_fee + o.surge_fee,
        0
      );
      return {
        platform: plat,
        count: pOrders.length,
        spend,
        fees,
        spendShare: totalSpend > 0 ? (spend / totalSpend) * 100 : 0,
        feeRate: spend > 0 ? (fees / spend) * 100 : 0,
      };
    });
  }, [orders]);

  const filteredOrders = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const filtered = orders.filter((order) => {
      if (platformFilter !== "all" && order.platform !== platformFilter) {
        return false;
      }
      if (statusFilter === "verified" && order.needs_review) {
        return false;
      }
      if (statusFilter === "review" && !order.needs_review) {
        return false;
      }
      if (q) {
        const matchesId = order.order_id.toLowerCase().includes(q);
        const matchesItem = order.line_items.some(
          (item) =>
            item.raw_name.toLowerCase().includes(q) ||
            item.canonical_name.toLowerCase().includes(q)
        );
        return matchesId || matchesItem;
      }
      return true;
    });

    if (sortBy === "spend") {
      return [...filtered].sort((a, b) => b.grand_total - a.grand_total);
    }
    if (sortBy === "fees") {
      return [...filtered].sort(
        (a, b) =>
          b.handling_fee +
          b.delivery_fee +
          b.surge_fee -
          (a.handling_fee + a.delivery_fee + a.surge_fee)
      );
    }
    return filtered;
  }, [orders, platformFilter, statusFilter, searchQuery, sortBy]);

  const avgFeePerOrder =
    stats && stats.total_orders > 0
      ? stats.total_hidden_fees / stats.total_orders
      : 0;

  const totalFees =
    feeTotals.handling + feeTotals.delivery + feeTotals.surge;

  return (
    <div className="space-y-6">
      {/* Editorial Command Header */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.2, 0, 0, 1] }}
        className="flex flex-wrap items-end justify-between gap-4 border-b border-[#1e2230] pb-4"
      >
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-[#FACC15]">
            Quick-Commerce Audit Terminal
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
            Spend, Hidden Fees &amp; 3D Telemetry
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={seeding}
            onClick={() => void seedDemo()}
            className="inline-flex items-center gap-2 border border-[#262c3d] bg-[#11141d] px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-zinc-200 transition-colors hover:border-zinc-400 hover:text-white disabled:opacity-50"
          >
            <Database className="h-3.5 w-3.5 text-[#FACC15]" />
            {seeding ? "Loading..." : "Load Sample Data"}
          </button>
          <button
            type="button"
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center gap-2 border border-zinc-100 bg-zinc-100 px-3 py-1.5 font-mono text-xs font-semibold uppercase tracking-wider text-zinc-950 transition-colors hover:bg-white"
          >
            <Upload className="h-3.5 w-3.5" />
            Upload PDFs
          </button>
          <button
            type="button"
            onClick={() => void refresh()}
            className="inline-flex items-center gap-2 border border-[#262c3d] bg-[#0c0e14] px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-zinc-400 transition-colors hover:border-zinc-400 hover:text-white"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Sync
          </button>
        </div>
      </motion.div>

      {error && (
        <div className="border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          <span className="font-mono text-xs font-semibold uppercase tracking-wider">
            API Error:
          </span>{" "}
          {error}
        </div>
      )}

      {/* 12-Col Hero Grid: 3D Perspective KPI Cards + Interactive WebGL 3D Stage */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:col-span-7">
          <PerspectiveCard spotlightColor="rgba(250, 204, 21, 0.14)">
            <div className="flex h-full flex-col justify-between p-5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
                    Total Gross Spend
                  </p>
                  <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-white tabular-nums">
                    {loading || !stats ? (
                      "--"
                    ) : (
                      <AnimatedNumber
                        value={stats.total_spend}
                        formatter={formatINR}
                      />
                    )}
                  </p>
                </div>
                <span className="border border-emerald-500/40 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-emerald-400 tabular-nums">
                  -{formatINR(feeTotals.discount)} saved
                </span>
              </div>

              <div className="mt-6">
                <div className="flex h-2 w-full bg-[#1a1f2e]">
                  {platformBreakdown.map((p) => (
                    <div
                      key={p.platform}
                      style={{
                        width: `${p.spendShare}%`,
                        backgroundColor: PLATFORM_META[p.platform].hex,
                      }}
                      className="h-full transition-all duration-300"
                    />
                  ))}
                </div>
                <div className="mt-2.5 flex flex-wrap gap-3 font-mono text-[10px] uppercase tracking-wider text-zinc-400">
                  {platformBreakdown.map((p) => (
                    <span
                      key={p.platform}
                      className="inline-flex items-center gap-1.5"
                    >
                      <span
                        className="inline-block h-2 w-2"
                        style={{ backgroundColor: PLATFORM_META[p.platform].hex }}
                      />
                      {PLATFORM_META[p.platform].label}{" "}
                      {p.spendShare.toFixed(0)}%
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </PerspectiveCard>

          <PerspectiveCard spotlightColor="rgba(244, 63, 94, 0.16)">
            <div className="flex h-full flex-col justify-between p-5">
              <div>
                <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
                  Hidden Fee Burden
                </p>
                <div className="mt-2 flex flex-wrap items-baseline gap-2.5">
                  <p className="font-mono text-3xl font-semibold tracking-tight text-rose-400 tabular-nums">
                    {loading || !stats ? (
                      "--"
                    ) : (
                      <AnimatedNumber
                        value={stats.total_hidden_fees}
                        formatter={formatINR}
                      />
                    )}
                  </p>
                  {stats && (
                    <span className="border border-rose-500/40 bg-rose-500/10 px-1.5 py-0.5 font-mono text-xs font-medium text-rose-300 tabular-nums">
                      {stats.hidden_fee_pct.toFixed(2)}%
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-6">
                <div className="flex h-2 w-full bg-[#1a1f2e]">
                  <div
                    className="h-full bg-zinc-200 transition-all duration-300"
                    style={{
                      width:
                        totalFees > 0
                          ? `${(feeTotals.handling / totalFees) * 100}%`
                          : "0%",
                    }}
                  />
                  <div
                    className="h-full bg-amber-400 transition-all duration-300"
                    style={{
                      width:
                        totalFees > 0
                          ? `${(feeTotals.delivery / totalFees) * 100}%`
                          : "0%",
                    }}
                  />
                  <div
                    className="h-full bg-rose-500 transition-all duration-300"
                    style={{
                      width:
                        totalFees > 0
                          ? `${(feeTotals.surge / totalFees) * 100}%`
                          : "0%",
                    }}
                  />
                </div>
                <div className="mt-2.5 flex justify-between font-mono text-[10px] uppercase tracking-wider text-zinc-400 tabular-nums">
                  <span>H: {formatINR(feeTotals.handling)}</span>
                  <span>D: {formatINR(feeTotals.delivery)}</span>
                  <span>S: {formatINR(feeTotals.surge)}</span>
                </div>
              </div>
            </div>
          </PerspectiveCard>

          <PerspectiveCard spotlightColor="rgba(16, 185, 129, 0.14)">
            <div className="flex h-full flex-col justify-between p-5">
              <div>
                <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
                  Orders Analyzed
                </p>
                <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-white tabular-nums">
                  {loading || !stats ? (
                    "--"
                  ) : (
                    <AnimatedNumber
                      value={stats.total_orders}
                      formatter={(v) => String(Math.round(v))}
                    />
                  )}
                </p>
              </div>
              <div className="mt-5 flex items-center justify-between border-t border-[#1e2230] pt-3 text-xs">
                <span className="font-mono text-[11px] text-zinc-400">
                  {stats
                    ? `${stats.total_orders - stats.needs_review_count} verified / ${stats.needs_review_count} flagged`
                    : "DuckDB Ledger"}
                </span>
                {stats && stats.needs_review_count > 0 && (
                  <Link
                    href="/review"
                    className="border border-rose-500/40 bg-rose-500/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-rose-300 hover:bg-rose-500/20"
                  >
                    Reconcile
                  </Link>
                )}
              </div>
            </div>
          </PerspectiveCard>

          <PerspectiveCard spotlightColor="rgba(192, 132, 252, 0.15)">
            <div className="flex h-full flex-col justify-between p-5">
              <div>
                <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
                  Avg Surcharge / Order
                </p>
                <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-white tabular-nums">
                  {loading || !stats ? (
                    "--"
                  ) : (
                    <AnimatedNumber
                      value={avgFeePerOrder}
                      formatter={formatINR}
                    />
                  )}
                </p>
              </div>
              <div className="mt-5 flex items-center justify-between border-t border-[#1e2230] pt-3 font-mono text-[11px] text-zinc-400">
                <span>Mean fee extraction</span>
                <Link
                  href="/fees"
                  className="uppercase tracking-wider text-[#C084FC] underline underline-offset-4 hover:text-white"
                >
                  Open X-Ray
                </Link>
              </div>
            </div>
          </PerspectiveCard>
        </div>

        {/* Right 5 Cols: Real Interactive 3D Three.js Telemetry Stage */}
        <div className="xl:col-span-5">
          <TelemetryStage3D
            data={platformBreakdown}
            activePlatform={platformFilter}
            onSelectPlatform={setPlatformFilter}
          />
        </div>
      </section>

      {/* Interactive 3D Platform Selector Matrix */}
      {orders.length > 0 && (
        <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {platformBreakdown.map((item) => {
            const active = platformFilter === item.platform;
            const hex = PLATFORM_META[item.platform].hex;
            return (
              <PerspectiveCard
                key={item.platform}
                active={active}
                spotlightColor={`${hex}22`}
                onClick={() =>
                  setPlatformFilter(active ? "all" : item.platform)
                }
              >
                <div className="flex items-center justify-between px-4 py-3.5">
                  <div className="flex items-center gap-3">
                    <PlatformBadge platform={item.platform} />
                    <div>
                      <p className="font-mono text-sm font-semibold text-white tabular-nums">
                        {formatINR(item.spend)}
                      </p>
                      <p className="font-mono text-[11px] text-zinc-400 tabular-nums">
                        {item.count} {item.count === 1 ? "order" : "orders"}
                      </p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="font-mono text-xs font-semibold text-rose-400 tabular-nums">
                      {formatINR(item.fees)} fees
                    </p>
                    <p className="font-mono text-[11px] text-zinc-400 tabular-nums">
                      {item.feeRate.toFixed(1)}% drain
                    </p>
                  </div>
                </div>
              </PerspectiveCard>
            );
          })}
        </section>
      )}

      {/* High-Density Invoice Ledger + Receipt X-Ray */}
      <section className="border border-[#1e2230] bg-[#0c0e14]">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1e2230] px-4 py-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-200">
              Invoice Ledger ({filteredOrders.length})
            </h2>

            <div className="flex items-center border border-[#262c3d] bg-[#080a0f] p-0.5">
              {(["all", "blinkit", "zepto", "swiggy"] as const).map((plat) => {
                const active = platformFilter === plat;
                return (
                  <button
                    key={plat}
                    type="button"
                    onClick={() => setPlatformFilter(plat)}
                    className={`relative px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider transition-colors ${
                      active
                        ? "text-zinc-950 font-semibold"
                        : "text-zinc-400 hover:text-white"
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="ledger-platform-tab"
                        transition={{
                          type: "spring",
                          stiffness: 500,
                          damping: 36,
                        }}
                        className="absolute inset-0 bg-zinc-100"
                      />
                    )}
                    <span className="relative z-10">{plat}</span>
                  </button>
                );
              })}
            </div>

            <div className="flex items-center border border-[#262c3d] bg-[#080a0f] p-0.5">
              {(
                [
                  ["all", "All"],
                  ["verified", "Verified"],
                  ["review", "Flagged"],
                ] as const
              ).map(([statusKey, label]) => {
                const active = statusFilter === statusKey;
                return (
                  <button
                    key={statusKey}
                    type="button"
                    onClick={() => setStatusFilter(statusKey)}
                    className={`px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider transition-colors ${
                      active
                        ? "bg-[#1c2130] font-semibold text-white"
                        : "text-zinc-400 hover:text-white"
                    }`}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Sort orders"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortKey)}
              className="border border-[#262c3d] bg-[#080a0f] px-2.5 py-1 font-mono text-xs text-zinc-200 focus:border-zinc-400 focus:outline-none"
            >
              <option value="newest">Sort: Newest</option>
              <option value="spend">Sort: Highest Total</option>
              <option value="fees">Sort: Highest Fees</option>
            </select>

            <div className="relative w-full sm:w-56">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter Order ID or item..."
                className="w-full border border-[#262c3d] bg-[#080a0f] py-1 pl-8 pr-2.5 font-mono text-xs text-white placeholder:text-zinc-500 focus:border-zinc-400 focus:outline-none"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#1e2230] bg-[#080a0f] font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                <th className="w-8 px-3 py-2.5" />
                <th className="px-4 py-2.5 font-medium">Order ID</th>
                <th className="px-4 py-2.5 font-medium">Date</th>
                <th className="px-4 py-2.5 font-medium">Platform</th>
                <th className="px-4 py-2.5 font-medium text-right">Items</th>
                <th className="px-4 py-2.5 font-medium text-right">Subtotal</th>
                <th className="px-4 py-2.5 font-medium text-right">Hidden Fees</th>
                <th className="px-4 py-2.5 font-medium text-right">Grand Total</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2230]">
              {!loading && filteredOrders.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-14 text-center">
                    <p className="font-mono text-xs text-zinc-400">
                      {orders.length === 0
                        ? "Ledger is empty. Upload invoice PDFs or load the 8-order sample dataset."
                        : "No orders match your current filters."}
                    </p>
                    {orders.length === 0 && (
                      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
                        <button
                          type="button"
                          onClick={() => setUploadOpen(true)}
                          className="inline-flex items-center gap-2 border border-zinc-100 bg-zinc-100 px-3.5 py-2 font-mono text-xs font-semibold uppercase tracking-wider text-zinc-950 hover:bg-white"
                        >
                          <Upload className="h-3.5 w-3.5" />
                          Upload PDF Invoices
                        </button>
                        <button
                          type="button"
                          disabled={seeding}
                          onClick={() => void seedDemo()}
                          className="inline-flex items-center gap-2 border border-[#262c3d] bg-[#11141d] px-3.5 py-2 font-mono text-xs uppercase tracking-wider text-zinc-200 hover:border-zinc-400 disabled:opacity-50"
                        >
                          <Database className="h-3.5 w-3.5 text-[#FACC15]" />
                          Load 8 Sample Orders
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ) : (
                filteredOrders.map((order) => {
                  const hiddenFees =
                    order.handling_fee + order.delivery_fee + order.surge_fee;
                  const feePct =
                    order.grand_total > 0
                      ? Math.min(100, (hiddenFees / order.grand_total) * 100)
                      : 0;
                  const isExpanded = expandedOrderId === order.order_id;

                  return (
                    <Fragment key={order.order_id}>
                      <tr
                        onClick={() =>
                          setExpandedOrderId(isExpanded ? null : order.order_id)
                        }
                        className={`cursor-pointer border-l-2 border-l-transparent transition-colors hover:bg-[#121622] ${PLATFORM_BORDER_HOVER[order.platform]}`}
                      >
                        <td className="px-3 py-3 text-zinc-500">
                          {isExpanded ? (
                            <ChevronDown className="h-4 w-4 text-zinc-200" />
                          ) : (
                            <ChevronRight className="h-4 w-4" />
                          )}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-white">
                          {order.order_id}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-zinc-400 tabular-nums">
                          {formatShortDate(order.order_date)}
                        </td>
                        <td className="px-4 py-3">
                          <PlatformBadge platform={order.platform} />
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-zinc-300 tabular-nums">
                          {order.line_items.length}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-zinc-300 tabular-nums">
                          {formatINR(order.subtotal)}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-rose-400 tabular-nums">
                          <div className="inline-flex flex-col items-end">
                            <span>{formatINR(hiddenFees)}</span>
                            <span className="mt-1 block h-1 w-14 bg-[#1a1f2e]">
                              <span
                                className="block h-full bg-rose-500"
                                style={{ width: `${feePct}%` }}
                              />
                            </span>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-white tabular-nums">
                          {formatINR(order.grand_total)}
                        </td>
                        <td
                          className="px-4 py-3"
                          onClick={(e) => e.stopPropagation()}
                        >
                          {order.needs_review ? (
                            <Link
                              href="/review"
                              className="inline-flex items-center border border-rose-500/40 bg-rose-500/10 px-2 py-0.5 font-mono text-[11px] uppercase tracking-wider text-rose-300 hover:bg-rose-500/20"
                            >
                              Needs Review
                            </Link>
                          ) : (
                            <span className="inline-flex items-center border border-emerald-500/40 bg-emerald-500/10 px-2 py-0.5 font-mono text-[11px] uppercase tracking-wider text-emerald-400">
                              Verified
                            </span>
                          )}
                        </td>
                      </tr>

                      <AnimatePresence initial={false}>
                        {isExpanded && (
                          <tr className="bg-[#080a0f]">
                            <td colSpan={9} className="border-t border-[#1e2230] p-4">
                              <motion.div
                                initial={{ opacity: 0, y: -6 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, y: -6 }}
                                transition={{ duration: 0.16 }}
                                className="grid grid-cols-1 gap-4 lg:grid-cols-3"
                              >
                                <div className="border border-[#1e2230] bg-[#0c0e14] lg:col-span-2">
                                  <div className="flex items-center justify-between border-b border-[#1e2230] px-3.5 py-2">
                                    <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-zinc-300">
                                      Extracted Line Items ({order.line_items.length})
                                    </span>
                                    <span className="font-mono text-[10px] uppercase text-zinc-500">
                                      SHA-256: {order.file_hash.slice(0, 12)}
                                    </span>
                                  </div>
                                  <div className="divide-y divide-[#1e2230]">
                                    {order.line_items.map((item, idx) => (
                                      <div
                                        key={`${order.order_id}-item-${idx}`}
                                        className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-xs"
                                      >
                                        <div>
                                          <p className="font-medium text-zinc-100">
                                            {item.raw_name}
                                          </p>
                                          <p className="font-mono text-[11px] text-zinc-500">
                                            canonical: {item.canonical_name}
                                          </p>
                                        </div>
                                        <div className="font-mono text-xs text-zinc-400 tabular-nums">
                                          {item.quantity} x{" "}
                                          {formatINR(item.unit_price)} ={" "}
                                          <span className="font-semibold text-white">
                                            {formatINR(item.total_price)}
                                          </span>
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                </div>

                                <div className="border border-[#1e2230] bg-[#0c0e14]">
                                  <div className="border-b border-[#1e2230] bg-[#121622] px-3.5 py-2 font-mono text-[11px] font-semibold uppercase tracking-widest text-white">
                                    Receipt X-Ray
                                  </div>
                                  <div className="divide-y divide-[#1e2230] text-xs">
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-zinc-400">Subtotal</span>
                                      <span className="font-mono text-zinc-100 tabular-nums">
                                        {formatINR(order.subtotal)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-zinc-400">Handling Fee</span>
                                      <span className="font-mono text-zinc-100 tabular-nums">
                                        {formatINR(order.handling_fee)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-zinc-400">Delivery Fee</span>
                                      <span className="font-mono text-amber-400 tabular-nums">
                                        {formatINR(order.delivery_fee)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-zinc-400">Surge Fee</span>
                                      <span className="font-mono text-rose-400 tabular-nums">
                                        {formatINR(order.surge_fee)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-zinc-400">Tax / GST</span>
                                      <span className="font-mono text-zinc-100 tabular-nums">
                                        {formatINR(order.tax)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-zinc-400">Discount</span>
                                      <span className="font-mono text-emerald-400 tabular-nums">
                                        -{formatINR(order.discount)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between bg-[#121622] px-3.5 py-2.5 font-semibold text-white">
                                      <span>Grand Total</span>
                                      <span className="font-mono tabular-nums">
                                        {formatINR(order.grand_total)}
                                      </span>
                                    </div>
                                  </div>
                                </div>
                              </motion.div>
                            </td>
                          </tr>
                        )}
                      </AnimatePresence>
                    </Fragment>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
