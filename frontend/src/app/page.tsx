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
  blinkit: "hover:border-l-[#EAB308]",
  zepto: "hover:border-l-[#7C3AED]",
  swiggy: "hover:border-l-[#EA580C]",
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
        className="flex flex-wrap items-end justify-between gap-4 border-b border-[#e4ddd0] pb-4"
      >
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-[#047857]">
            Quick-Commerce Audit Terminal
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-[#181615] sm:text-3xl">
            Spend, Hidden Fees &amp; 3D Telemetry
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={seeding}
            onClick={() => void seedDemo()}
            className="inline-flex items-center gap-2 border border-[#e4ddd0] bg-white px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-[#181615] transition-colors hover:border-[#181615] disabled:opacity-50"
          >
            <Database className="h-3.5 w-3.5 text-[#047857]" />
            {seeding ? "Loading..." : "Load Sample Data"}
          </button>
          <button
            type="button"
            onClick={() => setUploadOpen(true)}
            className="inline-flex items-center gap-2 border border-[#047857] bg-[#047857] px-3 py-1.5 font-mono text-xs font-semibold uppercase tracking-wider text-white transition-colors hover:bg-[#065f46]"
          >
            <Upload className="h-3.5 w-3.5" />
            Upload PDFs
          </button>
          <button
            type="button"
            onClick={() => void refresh()}
            className="inline-flex items-center gap-2 border border-[#e4ddd0] bg-white px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-[#78716c] transition-colors hover:border-[#181615] hover:text-[#181615]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Sync
          </button>
        </div>
      </motion.div>

      {error && (
        <div className="border border-[#C2410C]/40 bg-[#C2410C]/10 px-4 py-3 text-sm text-[#C2410C]">
          <span className="font-mono text-xs font-semibold uppercase tracking-wider">
            API Error:
          </span>{" "}
          {error}
        </div>
      )}

      {/* 12-Col Hero Grid: 3D Perspective KPI Cards + Interactive WebGL 3D Stage */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:col-span-7">
          <PerspectiveCard spotlightColor="rgba(4, 120, 87, 0.1)">
            <div className="flex h-full flex-col justify-between p-5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
                    Total Gross Spend
                  </p>
                  <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-[#181615] tabular-nums">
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
                <span className="border border-[#047857]/35 bg-[#047857]/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-[#047857] tabular-nums">
                  -{formatINR(feeTotals.discount)} saved
                </span>
              </div>

              <div className="mt-6">
                <div className="flex h-2 w-full bg-[#f2ede4]">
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
                <div className="mt-2.5 flex flex-wrap gap-3 font-mono text-[10px] uppercase tracking-wider text-[#78716c]">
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

          <PerspectiveCard spotlightColor="rgba(194, 65, 12, 0.1)">
            <div className="flex h-full flex-col justify-between p-5">
              <div>
                <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
                  Hidden Fee Burden
                </p>
                <div className="mt-2 flex flex-wrap items-baseline gap-2.5">
                  <p className="font-mono text-3xl font-semibold tracking-tight text-[#C2410C] tabular-nums">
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
                    <span className="border border-[#C2410C]/35 bg-[#C2410C]/10 px-1.5 py-0.5 font-mono text-xs font-medium text-[#C2410C] tabular-nums">
                      {stats.hidden_fee_pct.toFixed(2)}%
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-6">
                <div className="flex h-2 w-full bg-[#f2ede4]">
                  <div
                    className="h-full bg-[#181615] transition-all duration-300"
                    style={{
                      width:
                        totalFees > 0
                          ? `${(feeTotals.handling / totalFees) * 100}%`
                          : "0%",
                    }}
                  />
                  <div
                    className="h-full bg-[#B45309] transition-all duration-300"
                    style={{
                      width:
                        totalFees > 0
                          ? `${(feeTotals.delivery / totalFees) * 100}%`
                          : "0%",
                    }}
                  />
                  <div
                    className="h-full bg-[#C2410C] transition-all duration-300"
                    style={{
                      width:
                        totalFees > 0
                          ? `${(feeTotals.surge / totalFees) * 100}%`
                          : "0%",
                    }}
                  />
                </div>
                <div className="mt-2.5 flex justify-between font-mono text-[10px] uppercase tracking-wider text-[#78716c] tabular-nums">
                  <span>H: {formatINR(feeTotals.handling)}</span>
                  <span>D: {formatINR(feeTotals.delivery)}</span>
                  <span>S: {formatINR(feeTotals.surge)}</span>
                </div>
              </div>
            </div>
          </PerspectiveCard>

          <PerspectiveCard spotlightColor="rgba(4, 120, 87, 0.1)">
            <div className="flex h-full flex-col justify-between p-5">
              <div>
                <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
                  Orders Analyzed
                </p>
                <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-[#181615] tabular-nums">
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
              <div className="mt-5 flex items-center justify-between border-t border-[#e4ddd0] pt-3 text-xs">
                <span className="font-mono text-[11px] text-[#78716c]">
                  {stats
                    ? `${stats.total_orders - stats.needs_review_count} verified / ${stats.needs_review_count} flagged`
                    : "DuckDB Ledger"}
                </span>
                {stats && stats.needs_review_count > 0 && (
                  <Link
                    href="/review"
                    className="border border-[#C2410C]/40 bg-[#C2410C]/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-[#C2410C] hover:bg-[#C2410C]/20"
                  >
                    Reconcile
                  </Link>
                )}
              </div>
            </div>
          </PerspectiveCard>

          <PerspectiveCard spotlightColor="rgba(109, 40, 217, 0.09)">
            <div className="flex h-full flex-col justify-between p-5">
              <div>
                <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
                  Avg Surcharge / Order
                </p>
                <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-[#181615] tabular-nums">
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
              <div className="mt-5 flex items-center justify-between border-t border-[#e4ddd0] pt-3 font-mono text-[11px] text-[#78716c]">
                <span>Mean fee extraction</span>
                <Link
                  href="/fees"
                  className="uppercase tracking-wider text-[#047857] underline underline-offset-4 hover:text-[#181615]"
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

      {/* High-Density Invoice Ledger + Receipt X-Ray */}
      <section className="border border-[#e4ddd0] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e4ddd0] px-4 py-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-[#181615]">
              Invoice Ledger ({filteredOrders.length})
            </h2>

            <div className="flex items-center border border-[#e4ddd0] bg-[#faf8f4] p-0.5">
              {(["all", "blinkit", "zepto", "swiggy"] as const).map((plat) => {
                const active = platformFilter === plat;
                return (
                  <button
                    key={plat}
                    type="button"
                    onClick={() => setPlatformFilter(plat)}
                    className={`relative px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider transition-colors ${
                      active
                        ? "font-semibold text-white"
                        : "text-[#78716c] hover:text-[#181615]"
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
                        className="absolute inset-0 bg-[#047857]"
                      />
                    )}
                    <span className="relative z-10">{plat}</span>
                  </button>
                );
              })}
            </div>

            <div className="flex items-center border border-[#e4ddd0] bg-[#faf8f4] p-0.5">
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
                        ? "bg-white font-semibold text-[#181615]"
                        : "text-[#78716c] hover:text-[#181615]"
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
              className="border border-[#e4ddd0] bg-[#faf8f4] px-2.5 py-1 font-mono text-xs text-[#181615] focus:border-[#047857] focus:outline-none"
            >
              <option value="newest">Sort: Newest</option>
              <option value="spend">Sort: Highest Total</option>
              <option value="fees">Sort: Highest Fees</option>
            </select>

            <div className="relative w-full sm:w-56">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#78716c]" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter Order ID or item..."
                className="w-full border border-[#e4ddd0] bg-[#faf8f4] py-1 pl-8 pr-2.5 font-mono text-xs text-[#181615] placeholder:text-[#78716c] focus:border-[#047857] focus:outline-none"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#e4ddd0] bg-[#f2ede4] font-mono text-[11px] uppercase tracking-wider text-[#78716c]">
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
            <tbody className="divide-y divide-[#e4ddd0]">
              {!loading && filteredOrders.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-14 text-center">
                    <p className="font-mono text-xs text-[#78716c]">
                      {orders.length === 0
                        ? "Ledger is empty. Upload invoice PDFs or load the 8-order sample dataset."
                        : "No orders match your current filters."}
                    </p>
                    {orders.length === 0 && (
                      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
                        <button
                          type="button"
                          onClick={() => setUploadOpen(true)}
                          className="inline-flex items-center gap-2 border border-[#047857] bg-[#047857] px-3.5 py-2 font-mono text-xs font-semibold uppercase tracking-wider text-white hover:bg-[#065f46]"
                        >
                          <Upload className="h-3.5 w-3.5" />
                          Upload PDF Invoices
                        </button>
                        <button
                          type="button"
                          disabled={seeding}
                          onClick={() => void seedDemo()}
                          className="inline-flex items-center gap-2 border border-[#e4ddd0] bg-[#faf8f4] px-3.5 py-2 font-mono text-xs uppercase tracking-wider text-[#181615] hover:border-[#181615] disabled:opacity-50"
                        >
                          <Database className="h-3.5 w-3.5 text-[#047857]" />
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
                        className={`cursor-pointer border-l-2 border-l-transparent transition-colors hover:bg-[#faf8f4] ${PLATFORM_BORDER_HOVER[order.platform]}`}
                      >
                        <td className="px-3 py-3 text-[#78716c]">
                          {isExpanded ? (
                            <ChevronDown className="h-4 w-4 text-[#181615]" />
                          ) : (
                            <ChevronRight className="h-4 w-4" />
                          )}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-[#181615]">
                          {order.order_id}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-[#78716c] tabular-nums">
                          {formatShortDate(order.order_date)}
                        </td>
                        <td className="px-4 py-3">
                          <PlatformBadge platform={order.platform} />
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-[#181615] tabular-nums">
                          {order.line_items.length}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-[#181615] tabular-nums">
                          {formatINR(order.subtotal)}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-[#C2410C] tabular-nums">
                          <div className="inline-flex flex-col items-end">
                            <span>{formatINR(hiddenFees)}</span>
                            <span className="mt-1 block h-1 w-14 bg-[#f2ede4]">
                              <span
                                className="block h-full bg-[#C2410C]"
                                style={{ width: `${feePct}%` }}
                              />
                            </span>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-[#181615] tabular-nums">
                          {formatINR(order.grand_total)}
                        </td>
                        <td
                          className="px-4 py-3"
                          onClick={(e) => e.stopPropagation()}
                        >
                          {order.needs_review ? (
                            <Link
                              href="/review"
                              className="inline-flex items-center border border-[#C2410C]/40 bg-[#C2410C]/10 px-2 py-0.5 font-mono text-[11px] uppercase tracking-wider text-[#C2410C] hover:bg-[#C2410C]/20"
                            >
                              Needs Review
                            </Link>
                          ) : (
                            <span className="inline-flex items-center border border-[#047857]/35 bg-[#047857]/10 px-2 py-0.5 font-mono text-[11px] uppercase tracking-wider text-[#047857]">
                              Verified
                            </span>
                          )}
                        </td>
                      </tr>

                      <AnimatePresence initial={false}>
                        {isExpanded && (
                          <tr className="bg-[#faf8f4]">
                            <td colSpan={9} className="border-t border-[#e4ddd0] p-4">
                              <motion.div
                                initial={{ opacity: 0, y: -6 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, y: -6 }}
                                transition={{ duration: 0.16 }}
                                className="grid grid-cols-1 gap-4 lg:grid-cols-3"
                              >
                                <div className="border border-[#e4ddd0] bg-white lg:col-span-2">
                                  <div className="flex items-center justify-between border-b border-[#e4ddd0] bg-[#f2ede4] px-3.5 py-2">
                                    <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-[#181615]">
                                      Extracted Line Items ({order.line_items.length})
                                    </span>
                                    <span className="font-mono text-[10px] uppercase text-[#78716c]">
                                      SHA-256: {order.file_hash.slice(0, 12)}
                                    </span>
                                  </div>
                                  <div className="divide-y divide-[#e4ddd0]">
                                    {order.line_items.map((item, idx) => (
                                      <div
                                        key={`${order.order_id}-item-${idx}`}
                                        className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-xs"
                                      >
                                        <div>
                                          <p className="font-medium text-[#181615]">
                                            {item.raw_name}
                                          </p>
                                          <p className="font-mono text-[11px] text-[#78716c]">
                                            canonical: {item.canonical_name}
                                          </p>
                                        </div>
                                        <div className="font-mono text-xs text-[#78716c] tabular-nums">
                                          {item.quantity} x{" "}
                                          {formatINR(item.unit_price)} ={" "}
                                          <span className="font-semibold text-[#181615]">
                                            {formatINR(item.total_price)}
                                          </span>
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                </div>

                                <div className="border border-[#e4ddd0] bg-white">
                                  <div className="border-b border-[#e4ddd0] bg-[#181615] px-3.5 py-2 font-mono text-[11px] font-semibold uppercase tracking-widest text-white">
                                    Receipt X-Ray
                                  </div>
                                  <div className="divide-y divide-[#e4ddd0] text-xs">
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-[#78716c]">Subtotal</span>
                                      <span className="font-mono text-[#181615] tabular-nums">
                                        {formatINR(order.subtotal)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-[#78716c]">Handling Fee</span>
                                      <span className="font-mono text-[#181615] tabular-nums">
                                        {formatINR(order.handling_fee)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-[#78716c]">Delivery Fee</span>
                                      <span className="font-mono text-[#B45309] tabular-nums">
                                        {formatINR(order.delivery_fee)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-[#78716c]">Surge Fee</span>
                                      <span className="font-mono text-[#C2410C] tabular-nums">
                                        {formatINR(order.surge_fee)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-[#78716c]">Tax / GST</span>
                                      <span className="font-mono text-[#181615] tabular-nums">
                                        {formatINR(order.tax)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between px-3.5 py-2">
                                      <span className="text-[#78716c]">Discount</span>
                                      <span className="font-mono text-[#047857] tabular-nums">
                                        -{formatINR(order.discount)}
                                      </span>
                                    </div>
                                    <div className="flex justify-between bg-[#f2ede4] px-3.5 py-2.5 font-semibold text-[#181615]">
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
