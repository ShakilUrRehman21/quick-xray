"use client";

import { Fragment, useMemo, useState } from "react";
import Link from "next/link";
import {
  ChevronDown,
  ChevronRight,
  Database,
  Search,
  Upload,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { useLedger } from "@/components/LedgerContext";
import { PerspectiveCard } from "@/components/PerspectiveCard";
import { PlatformBadge } from "@/components/PlatformBadge";
import { TelemetryStage3D } from "@/components/TelemetryStage3D";
import { formatINR, formatShortDate } from "@/lib/format";
import type { Platform } from "@/lib/types";

type PlatformFilter = "all" | Platform;
type OverviewTab = "receipts" | "3d";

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
  const [activeTab, setActiveTab] = useState<OverviewTab>("receipts");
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
    return orders.filter((order) => {
      if (platformFilter !== "all" && order.platform !== platformFilter) {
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
  }, [orders, platformFilter, searchQuery]);

  const avgFeePerOrder =
    stats && stats.total_orders > 0
      ? stats.total_hidden_fees / stats.total_orders
      : 0;

  return (
    <div className="space-y-6">
      {error && (
        <div className="flex flex-wrap items-center justify-between gap-3 border border-[#C2410C]/40 bg-[#C2410C]/10 px-4 py-3 text-sm text-[#C2410C]">
          <div>
            <span className="font-mono text-xs font-semibold uppercase tracking-wider">
              Connection Issue:
            </span>{" "}
            Could not reach the receipt server ({error}). Check that the backend
            is running.
          </div>
          <button
            type="button"
            onClick={() => void refresh()}
            className="border border-[#C2410C]/40 bg-white px-3 py-1 font-mono text-xs font-semibold uppercase tracking-wider text-[#C2410C] hover:bg-[#C2410C] hover:text-white"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && orders.length === 0 ? (
        <section className="border border-[#e4ddd0] bg-white p-8 sm:p-10">
          <div className="max-w-2xl">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#047857]">
              Getting Started
            </p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-[#181615]">
              Start tracking your grocery receipts
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#78716c]">
              Upload Blinkit, Zepto, or Swiggy Instamart PDF invoices to see
              what you actually spent, how much went to handling, delivery, and
              surge fees, and which everyday items got more expensive.
            </p>

            <div className="mt-6 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => setUploadOpen(true)}
                className="inline-flex items-center gap-2 border border-[#047857] bg-[#047857] px-4 py-2.5 font-mono text-xs font-semibold uppercase tracking-wider text-white transition-colors hover:bg-[#065f46]"
              >
                <Upload className="h-4 w-4" />
                Upload PDF Receipts
              </button>
              <button
                type="button"
                disabled={seeding}
                onClick={() => void seedDemo()}
                className="inline-flex items-center gap-2 border border-[#e4ddd0] bg-[#faf8f4] px-4 py-2.5 font-mono text-xs uppercase tracking-wider text-[#181615] transition-colors hover:border-[#181615] disabled:opacity-50"
              >
                <Database className="h-4 w-4 text-[#047857]" />
                {seeding ? "Loading Samples..." : "Try with Sample Receipts"}
              </button>
            </div>

            <div className="mt-8 grid grid-cols-1 gap-3 border-t border-[#e4ddd0] pt-6 sm:grid-cols-3">
              <div className="border border-[#e4ddd0] bg-[#faf8f4] p-3.5">
                <p className="font-mono text-[10px] uppercase tracking-widest text-[#047857]">
                  01 / Upload
                </p>
                <p className="mt-1 text-xs font-medium text-[#181615]">
                  Drop PDF invoices from your email or app history
                </p>
              </div>
              <div className="border border-[#e4ddd0] bg-[#faf8f4] p-3.5">
                <p className="font-mono text-[10px] uppercase tracking-widest text-[#047857]">
                  02 / Extra Fees
                </p>
                <p className="mt-1 text-xs font-medium text-[#181615]">
                  Separate handling, delivery, and surge fees from item cost
                </p>
              </div>
              <div className="border border-[#e4ddd0] bg-[#faf8f4] p-3.5">
                <p className="font-mono text-[10px] uppercase tracking-widest text-[#047857]">
                  03 / Price Changes
                </p>
                <p className="mt-1 text-xs font-medium text-[#181615]">
                  Track repeat staples across apps on a normalized unit basis
                </p>
              </div>
            </div>
          </div>
        </section>
      ) : (
        <>

      {/* 4 Clean KPI Cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <PerspectiveCard spotlightColor="rgba(4, 120, 87, 0.08)">
          <div className="p-5">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
              Total Spent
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
            <p className="mt-2 font-mono text-[11px] text-[#047857] tabular-nums">
              {formatINR(feeTotals.discount)} saved in discounts
            </p>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(194, 65, 12, 0.08)">
          <div className="p-5">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
              Extra Fees Paid
            </p>
            <p className="mt-2 font-mono text-3xl font-semibold tracking-tight text-[#C2410C] tabular-nums">
              {loading || !stats ? (
                "--"
              ) : (
                <AnimatedNumber
                  value={stats.total_hidden_fees}
                  formatter={formatINR}
                />
              )}
            </p>
            <p className="mt-2 font-mono text-[11px] text-[#78716c] tabular-nums">
              {stats ? `${stats.hidden_fee_pct.toFixed(1)}% of total spend` : "Handling, delivery & surge"}
            </p>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(4, 120, 87, 0.08)">
          <div className="p-5">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
              Receipts Tracked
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
            <div className="mt-2 flex items-center justify-between font-mono text-[11px] text-[#78716c]">
              <span>
                {stats
                  ? `${stats.total_orders - stats.needs_review_count} verified`
                  : "Local ledger"}
              </span>
              {stats && stats.needs_review_count > 0 && (
                <Link
                  href="/review"
                  className="text-[#C2410C] underline underline-offset-4 hover:text-[#181615]"
                >
                  {stats.needs_review_count} to review
                </Link>
              )}
            </div>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(109, 40, 217, 0.08)">
          <div className="p-5">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
              Avg Extra Fee / Order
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
            <div className="mt-2 flex items-center justify-between font-mono text-[11px] text-[#78716c]">
              <span>Per receipt</span>
              <Link
                href="/fees"
                className="text-[#047857] underline underline-offset-4 hover:text-[#181615]"
              >
                Fee breakdown
              </Link>
            </div>
          </div>
        </PerspectiveCard>
      </section>

      {/* Focused Single-View Switcher: Receipts List vs 3D App Comparison */}
      <div className="flex items-center justify-between border-b border-[#e4ddd0] pb-2">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setActiveTab("receipts")}
            className={`border px-3 py-1.5 font-mono text-xs uppercase tracking-wider transition-colors ${
              activeTab === "receipts"
                ? "border-[#181615] bg-[#181615] font-semibold text-white"
                : "border-[#e4ddd0] bg-white text-[#78716c] hover:text-[#181615]"
            }`}
          >
            Receipts ({filteredOrders.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("3d")}
            className={`border px-3 py-1.5 font-mono text-xs uppercase tracking-wider transition-colors ${
              activeTab === "3d"
                ? "border-[#047857] bg-[#047857] font-semibold text-white"
                : "border-[#e4ddd0] bg-white text-[#78716c] hover:text-[#181615]"
            }`}
          >
            3D App Comparison
          </button>
        </div>
      </div>

      {activeTab === "3d" ? (
        <section>
          <TelemetryStage3D
            data={platformBreakdown}
            activePlatform={platformFilter}
            onSelectPlatform={(plat) => {
              setPlatformFilter(plat);
            }}
          />
        </section>
      ) : (
      <section className="border border-[#e4ddd0] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e4ddd0] px-4 py-3">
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

          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#78716c]" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search order ID or item..."
              className="w-full border border-[#e4ddd0] bg-[#faf8f4] py-1 pl-8 pr-2.5 font-mono text-xs text-[#181615] placeholder:text-[#78716c] focus:border-[#047857] focus:outline-none"
            />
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
      )}
        </>
      )}
    </div>
  );
}
