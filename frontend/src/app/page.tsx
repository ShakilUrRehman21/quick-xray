"use client";

import { ReceiptRow } from "@/components/ReceiptRow";
import { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import {
  BarChart,
  Bar,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useLedger } from "@/components/LedgerContext";
import { usePagedOrders } from "@/lib/usePagedOrders";
import { PlatformBadge } from "@/components/PlatformBadge";
import { Pagination } from "@/components/Pagination";
import {
  FeeBreakdown,
  Loading,
  Notice,
  PageHeader,
  chartTooltip,
} from "@/components/Design";
import { deleteOrder, resetLedger } from "@/lib/api";
import { formatINR, formatMonthLabel } from "@/lib/format";
import type { ParsedOrder, Platform } from "@/lib/types";

const APPS: Platform[] = ["blinkit", "zepto", "swiggy"];

export default function OverviewPage() {
  const {
    stats,
    platforms,
    monthlySpend,
    loading,
    seeding,
    seedDemo,
    setUploadOpen,
    receiptQuery,
    setReceiptQuery,
    refresh,
  } = useLedger();
  const [filter, setFilter] = useState<{
    platform: Platform | "all";
    query: string;
  }>({ platform: "all", query: receiptQuery });
  const platform = filter.query === receiptQuery ? filter.platform : "all";
  const [pageState, setPageState] = useState({
    index: 0,
    query: receiptQuery,
    platform,
  });
  const page =
    pageState.query === receiptQuery && pageState.platform === platform
      ? pageState.index
      : 0;
  const setPage = (i: number) =>
    setPageState({ index: i, query: receiptQuery, platform });
  const [expanded, setExpanded] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);
  const {
    orders,
    hasNext,
    loading: ordersLoading,
    error: ordersError,
  } = usePagedOrders({
    page,
    search: receiptQuery,
    platform: platform === "all" ? undefined : platform,
  });
  const totals = useMemo(
    () =>
      platforms.reduce(
        (s, p) => ({
          handling: s.handling + p.handling,
          delivery: s.delivery + p.delivery,
          surge: s.surge + p.surge,
          discount: s.discount + p.discount,
        }),
        { handling: 0, delivery: 0, surge: 0, discount: 0 },
      ),
    [platforms],
  );
  const chart = useMemo(
    () => monthlySpend.map((m) => ({ ...m, label: formatMonthLabel(m.month) })),
    [monthlySpend],
  );
  const verified =
    (stats?.total_orders ?? 0) - (stats?.needs_review_count ?? 0);
  const avg = verified ? (stats?.total_hidden_fees ?? 0) / verified : 0;
  async function reset() {
    const count = stats?.total_orders;
    if (!count || resetting) return;
    if (
      !window.confirm(
        `Permanently delete ${count === 1 ? "1 receipt" : "all " + count + " receipts"} from your local ledger? This includes imports and samples across all filters. Your original files will stay on disk. This cannot be undone.`,
      )
    )
      return;
    setResetting(true);
    setResetError(null);
    try {
      await resetLedger(count);
      setReceiptQuery("");
      setFilter({ platform: "all", query: "" });
      setPageState({ index: 0, query: "", platform: "all" });
      setExpanded(null);
      setActionError(null);
      await refresh();
    } catch (err) {
      setResetError(
        err instanceof Error ? err.message : "Could not reset ledger.",
      );
    } finally {
      setResetting(false);
    }
  }
  async function remove(order: ParsedOrder) {
    if (
      !window.confirm("Permanently delete this receipt from your local ledger?")
    )
      return;
    setDeleting(order.order_id);
    setActionError(null);
    try {
      await deleteOrder(order.order_id);
      setExpanded(null);
      await refresh();
      if (orders.length === 1 && page > 0) setPage(page - 1);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not delete receipt",
      );
    } finally {
      setDeleting(null);
    }
  }
  return (
    <>
      <PageHeader
        title="Your ledger."
        description="Spending, extra charges and receipts across your grocery apps."
        action={
          <div className="flex flex-wrap items-center gap-3">
            <span className="qx-small">
              {chart.length
                ? "All time · " +
                  chart[0].label +
                  " – " +
                  chart[chart.length - 1].label
                : "All time"}
            </span>
            {!!stats?.total_orders && (
              <button
                className="qx-btn danger"
                onClick={() => void reset()}
                disabled={resetting || seeding || !!deleting}
              >
                <Trash2 size={15} />
                {resetting ? "Resetting…" : "Reset ledger"}
              </button>
            )}
          </div>
        }
      />
      {resetError && (
        <div role="alert" className="qx-alert">
          {resetError}
        </div>
      )}
      {loading ? (
        <Loading />
      ) : !stats || stats.total_orders === 0 ? (
        <>
          <section className="qx-onboard">
            <div className="qx-onboard-copy">
              <h2>Know what you really paid.</h2>
              <p>
                Import grocery receipts to see the cost of your basket, the fees
                behind it and how prices change over time.
              </p>
              <div className="flex flex-wrap items-center gap-3">
                <button
                  className="qx-btn light"
                  onClick={() => setUploadOpen(true)}
                >
                  <Upload size={16} /> Import receipts <ArrowRight size={15} />
                </button>
                <button
                  className="qx-btn !bg-transparent !text-white !border-[#779080]"
                  disabled={seeding}
                  onClick={() => void seedDemo()}
                >
                  {seeding ? "Loading..." : "Try sample receipts"}
                </button>
              </div>
            </div>
            <div className="qx-onboard-visual">
              <div className="qx-paper-receipt">
                <div className="receipt-caption">Example receipt</div>
                <div className="receipt-total">{formatINR(462)}</div>
                <div className="rule" />
                <div className="total-row">
                  <span>Groceries</span>
                  <b>{formatINR(420)}</b>
                </div>
                <div className="total-row">
                  <span>Delivery</span>
                  <b>{formatINR(25)}</b>
                </div>
                <div className="total-row">
                  <span>Handling</span>
                  <b>{formatINR(7)}</b>
                </div>
                <div className="total-row">
                  <span>Surge</span>
                  <b>{formatINR(10)}</b>
                </div>
                <div className="rule" />
                <div className="total-row emph">
                  <span>Extra fees</span>
                  <b>{formatINR(42)}</b>
                </div>
                <div className="qx-small mt-3">9.1% of the amount paid</div>
                <div className="qx-bar mt-2">
                  <span style={{ width: "90.9%", background: "#47725e" }} />
                  <span style={{ width: "9.1%", background: "#c54e34" }} />
                </div>
              </div>
            </div>
          </section>
          <section className="qx-panel qx-panel-section mt-5">
            <h2>Supported receipts</h2>
            <div className="flex flex-wrap gap-x-7 gap-y-4 mt-5">
              {APPS.map((p) => (
                <PlatformBadge key={p} platform={p} />
              ))}
            </div>
            <p className="qx-sub mt-4">
              PDF receipts, photos and screenshots (PNG, JPG, WebP). Processing
              stays on this device.
            </p>
          </section>
        </>
      ) : (
        <>
          {!!stats.needs_review_count && (
            <div className="qx-alert">
              <span>
                <b>
                  {stats.needs_review_count}{" "}
                  {stats.needs_review_count === 1
                    ? "receipt needs"
                    : "receipts need"}{" "}
                  review.
                </b>{" "}
                Unverified amounts are excluded from analytics.
              </span>
              <Link href="/review" className="qx-btn">
                Review <ArrowRight size={14} />
              </Link>
            </div>
          )}
          <div className="qx-hero-grid">
            <section className="qx-spend">
              <div className="qx-spend-top">
                <div>
                  <h2>Total paid</h2>
                  <div className="qx-spend-total">
                    {formatINR(stats.total_spend)}
                  </div>
                  <p className="meta">
                    {verified} verified{" "}
                    {verified === 1 ? "receipt" : "receipts"} · all platforms
                  </p>
                </div>
                <span className="rounded-md border border-[#76907b] p-2 text-[#c3d5be]">
                  <ArrowDownRight size={21} />
                </span>
              </div>
              <div className="qx-spend-chart">
                {chart.length ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={chart}
                      margin={{ top: 12, right: 4, left: -18, bottom: 0 }}
                    >
                      <CartesianGrid
                        vertical={false}
                        stroke="#668477"
                        strokeDasharray="3 5"
                        opacity={0.45}
                      />
                      <XAxis
                        dataKey="label"
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: "#c5d4c8", fontSize: 12 }}
                      />
                      <YAxis
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: "#c5d4c8", fontSize: 11 }}
                        tickFormatter={(v) =>
                          v >= 1000 ? v / 1000 + "k" : String(v)
                        }
                      />
                      <Tooltip
                        contentStyle={chartTooltip}
                        formatter={(v) => formatINR(Number(v))}
                        cursor={{ fill: "#ffffff10" }}
                      />
                      <Bar
                        dataKey="spend"
                        name="Total paid"
                        fill="#d5e2b7"
                        radius={[5, 5, 0, 0]}
                        maxBarSize={70}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="grid h-full place-items-center text-sm text-[#c5d4c8]">
                    Verify receipts to see spending history.
                  </div>
                )}
              </div>
            </section>
            <section className="qx-panel qx-side-hero">
              <div className="qx-panel-head !mb-1">
                <h2>Extra fees</h2>
                <Link
                  href="/fees"
                  aria-label="See fee details"
                  className="qx-btn quiet !p-1"
                >
                  <ArrowUpRight size={19} />
                </Link>
              </div>
              <div className="qx-fee-figure">
                {formatINR(stats.total_hidden_fees)}
              </div>
              <p className="qx-sub mb-6">
                {stats.hidden_fee_pct.toFixed(1)}% of verified spending
              </p>
              <FeeBreakdown {...totals} />
              <hr className="qx-divider !mt-auto !mb-3" />
              <Link
                href="/fees"
                className="flex items-center justify-between text-sm font-semibold text-[#365744]"
              >
                Explore fee breakdown <ArrowRight size={16} />
              </Link>
            </section>
          </div>
          <div className="qx-summary-grid">
            <section className="qx-panel qx-summary-item">
              <div className="qx-sub">Receipts tracked</div>
              <div className="value">{stats.total_orders}</div>
              <div className="qx-small">{verified} verified</div>
            </section>
            <section className="qx-panel qx-summary-item">
              <div className="qx-sub">Average fees per receipt</div>
              <div className="value">{formatINR(avg)}</div>
              <div className="qx-small">Verified receipts only</div>
            </section>
            <section className="qx-panel qx-summary-item">
              <div className="qx-sub">Discounts recorded</div>
              <div className="value">{formatINR(totals.discount)}</div>
              <div className="qx-small">Across verified receipts</div>
            </section>
          </div>
          <section className="mb-6">
            <div className="flex items-center justify-between mb-3">
              <h2 className="qx-section-title">Spending by app</h2>
              <Link href="/fees" className="qx-small flex items-center gap-1">
                Compare fees <ArrowRight size={13} />
              </Link>
            </div>
            <div className="qx-platform-grid">
              {APPS.map((p) => {
                const row = platforms.find((r) => r.platform === p);
                const spend = row?.spend ?? 0,
                  share = stats.total_spend
                    ? (spend / stats.total_spend) * 100
                    : 0;
                return (
                  <button
                    key={p}
                    onClick={() => {
                      setFilter({ platform: p, query: receiptQuery });
                      setPage(0);
                      document
                        .getElementById("receipts")
                        ?.scrollIntoView({ behavior: "smooth" });
                    }}
                    className="qx-panel qx-platform-tile text-left hover:border-[#9ca89b]"
                  >
                    <div className="flex justify-between items-center">
                      <PlatformBadge platform={p} />
                      <ArrowUpRight size={15} className="text-[#8c998b]" />
                    </div>
                    <div className="value">{formatINR(spend)}</div>
                    <div className="qx-bar">
                      <span
                        style={{ width: share + "%", background: "#47725e" }}
                      />
                    </div>
                    <p className="qx-small mt-2">
                      {row?.count ?? 0} verified · {share.toFixed(1)}% of spend
                    </p>
                  </button>
                );
              })}
            </div>
          </section>
          <section className="qx-panel" id="receipts">
            <header className="qx-panel-section flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2>Receipts</h2>
                <p className="qx-sub mt-1">
                  Search or open a receipt to inspect its details.
                </p>
              </div>
              <div className="flex flex-wrap gap-2 items-center">
                <div className="qx-search w-60 max-w-full">
                  <Search size={16} />
                  <input
                    aria-label="Search receipts"
                    placeholder="Order or product"
                    value={receiptQuery}
                    onChange={(e) => {
                      setFilter({ platform, query: e.target.value });
                      setReceiptQuery(e.target.value);
                      setPage(0);
                    }}
                  />
                </div>
                <select
                  aria-label="Filter platform"
                  className="qx-select"
                  value={platform}
                  onChange={(e) => {
                    setFilter({
                      platform: e.target.value as Platform | "all",
                      query: receiptQuery,
                    });
                    setPage(0);
                  }}
                >
                  <option value="all">All apps</option>
                  {APPS.map((p) => (
                    <option key={p} value={p}>
                      {p === "swiggy"
                        ? "Swiggy"
                        : p === "zepto"
                          ? "Zepto"
                          : "Blinkit"}
                    </option>
                  ))}
                </select>
              </div>
            </header>
            {actionError && (
              <div className="px-4">
                <Notice>{actionError}</Notice>
              </div>
            )}
            {ordersError && (
              <div className="px-4">
                <Notice>{ordersError}</Notice>
              </div>
            )}
            <div className="qx-table-wrap">
              <table className="qx-table">
                <thead>
                  <tr>
                    <th>Receipt</th>
                    <th>App</th>
                    <th>Date</th>
                    <th className="right">Extra fees</th>
                    <th className="right">Total paid</th>
                    <th>Status</th>
                    <th aria-label="Details" />
                  </tr>
                </thead>
                <tbody>
                  {ordersLoading ? (
                    <tr>
                      <td colSpan={7} className="text-center !p-8">
                        Loading receipts...
                      </td>
                    </tr>
                  ) : orders.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="text-center !p-8">
                        No matching receipts.
                      </td>
                    </tr>
                  ) : (
                    orders.map((order) => (
                      <ReceiptRow
                        key={order.order_id}
                        order={order}
                        opened={expanded === order.order_id}
                        deleting={deleting === order.order_id}
                        onToggle={() =>
                          setExpanded(
                            expanded === order.order_id ? null : order.order_id,
                          )
                        }
                        onDelete={() => void remove(order)}
                      />
                    ))
                  )}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              hasNext={hasNext}
              loading={ordersLoading}
              onChange={setPage}
            />
          </section>
        </>
      )}
    </>
  );
}
