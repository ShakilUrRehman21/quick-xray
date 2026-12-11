"use client";

import { useEffect, useMemo, useState } from "react";
import { motion } from "motion/react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { useLedger } from "@/components/LedgerContext";
import { PerspectiveCard } from "@/components/PerspectiveCard";
import { PlatformBadge } from "@/components/PlatformBadge";
import { fetchMonthlyFees } from "@/lib/api";
import { formatINR, formatMonthLabel, PLATFORM_META } from "@/lib/format";
import type { MonthlyFeeStat, Platform } from "@/lib/types";

const PLATFORMS: Platform[] = ["blinkit", "zepto", "swiggy"];
type PlatformFilter = "all" | Platform;
type ChartMode = "stacked" | "platform";

export default function FeesPage() {
  const { orders } = useLedger();
  const [monthlyStats, setMonthlyStats] = useState<MonthlyFeeStat[]>([]);
  const [selectedPlatform, setSelectedPlatform] =
    useState<PlatformFilter>("all");
  const [chartMode, setChartMode] = useState<ChartMode>("stacked");
  const [shiftPct, setShiftPct] = useState<number>(100);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchMonthlyFees()
      .then((feesData) => {
        if (!active) return;
        setMonthlyStats(feesData);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Failed to load fee analytics."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [orders]);

  const filteredMonthlyStats = useMemo(() => {
    if (selectedPlatform === "all") return monthlyStats;
    return monthlyStats.filter((row) => row.platform === selectedPlatform);
  }, [monthlyStats, selectedPlatform]);

  const feeTotals = useMemo(() => {
    return filteredMonthlyStats.reduce(
      (acc, row) => ({
        handling: acc.handling + row.handling_fee,
        delivery: acc.delivery + row.delivery_fee,
        surge: acc.surge + row.surge_fee,
        discount: acc.discount + row.discount,
      }),
      { handling: 0, delivery: 0, surge: 0, discount: 0 }
    );
  }, [filteredMonthlyStats]);

  const stackedChartData = useMemo(() => {
    const byMonth = new Map<
      string,
      {
        month: string;
        label: string;
        handling_fee: number;
        delivery_fee: number;
        surge_fee: number;
      }
    >();

    for (const row of filteredMonthlyStats) {
      const existing = byMonth.get(row.month) ?? {
        month: row.month,
        label: formatMonthLabel(row.month),
        handling_fee: 0,
        delivery_fee: 0,
        surge_fee: 0,
      };
      existing.handling_fee = Number(
        (existing.handling_fee + row.handling_fee).toFixed(2)
      );
      existing.delivery_fee = Number(
        (existing.delivery_fee + row.delivery_fee).toFixed(2)
      );
      existing.surge_fee = Number(
        (existing.surge_fee + row.surge_fee).toFixed(2)
      );
      byMonth.set(row.month, existing);
    }

    return Array.from(byMonth.values()).sort((a, b) =>
      a.month.localeCompare(b.month)
    );
  }, [filteredMonthlyStats]);

  const platformChartData = useMemo(() => {
    const byMonth = new Map<
      string,
      {
        month: string;
        label: string;
        blinkit: number;
        zepto: number;
        swiggy: number;
      }
    >();

    for (const row of monthlyStats) {
      const existing = byMonth.get(row.month) ?? {
        month: row.month,
        label: formatMonthLabel(row.month),
        blinkit: 0,
        zepto: 0,
        swiggy: 0,
      };
      const sum = row.handling_fee + row.delivery_fee + row.surge_fee;
      existing[row.platform] = Number((existing[row.platform] + sum).toFixed(2));
      byMonth.set(row.month, existing);
    }

    return Array.from(byMonth.values()).sort((a, b) =>
      a.month.localeCompare(b.month)
    );
  }, [monthlyStats]);

  const platformComparison = useMemo(() => {
    const rows = PLATFORMS.map((platform) => {
      const pOrders = orders.filter((o) => o.platform === platform);
      const count = pOrders.length;
      const totalHandling = pOrders.reduce((acc, o) => acc + o.handling_fee, 0);
      const totalDelivery = pOrders.reduce((acc, o) => acc + o.delivery_fee, 0);
      const totalSurge = pOrders.reduce((acc, o) => acc + o.surge_fee, 0);
      const totalDiscount = pOrders.reduce((acc, o) => acc + o.discount, 0);
      const totalSpend = pOrders.reduce((acc, o) => acc + o.grand_total, 0);
      const totalHidden = totalHandling + totalDelivery + totalSurge;

      return {
        platform,
        orders: count,
        avgHandling: count > 0 ? totalHandling / count : 0,
        avgDelivery: count > 0 ? totalDelivery / count : 0,
        avgSurge: count > 0 ? totalSurge / count : 0,
        avgHidden: count > 0 ? totalHidden / count : 0,
        feeDrainPct: totalSpend > 0 ? (totalHidden / totalSpend) * 100 : 0,
        totalDiscount,
        totalHidden,
      };
    });
    const maxAvg = Math.max(...rows.map((r) => r.avgHidden), 1);
    return rows.map((r) => ({ ...r, barWidth: (r.avgHidden / maxAvg) * 100 }));
  }, [orders]);

  const simulator = useMemo(() => {
    const activeRows = platformComparison.filter((r) => r.orders > 0);
    if (activeRows.length < 2) return null;
    const sorted = [...activeRows].sort((a, b) => a.avgHidden - b.avgHidden);
    const cheapest = sorted[0];
    const totalOrders = activeRows.reduce((acc, r) => acc + r.orders, 0);
    const actualHidden = activeRows.reduce((acc, r) => acc + r.totalHidden, 0);
    const projectedIfCheapest = cheapest.avgHidden * totalOrders;
    const maxSavings = Math.max(0, actualHidden - projectedIfCheapest);
    return {
      cheapestPlatform: cheapest.platform,
      cheapestAvg: cheapest.avgHidden,
      savings: (maxSavings * shiftPct) / 100,
    };
  }, [platformComparison, shiftPct]);

  const totalCombinedFees =
    feeTotals.handling + feeTotals.delivery + feeTotals.surge;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#1e2230] pb-4">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-rose-400">
            Fee Decomposition
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
            Hidden Fee X-Ray
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center border border-[#262c3d] bg-[#080a0f] p-0.5">
            {(
              [
                ["stacked", "Fee Type"],
                ["platform", "By Platform"],
              ] as const
            ).map(([mode, label]) => {
              const active = chartMode === mode;
              return (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setChartMode(mode)}
                  className={`relative px-2.5 py-1 font-mono text-xs uppercase tracking-wider transition-colors ${
                    active
                      ? "font-semibold text-zinc-950"
                      : "text-zinc-400 hover:text-white"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="fees-chart-mode"
                      transition={{
                        type: "spring",
                        stiffness: 500,
                        damping: 36,
                      }}
                      className="absolute inset-0 bg-zinc-100"
                    />
                  )}
                  <span className="relative z-10">{label}</span>
                </button>
              );
            })}
          </div>

          {chartMode === "stacked" && (
            <div className="flex items-center border border-[#262c3d] bg-[#080a0f] p-0.5">
              {(["all", "blinkit", "zepto", "swiggy"] as const).map((plat) => {
                const active = selectedPlatform === plat;
                return (
                  <button
                    key={plat}
                    type="button"
                    onClick={() => setSelectedPlatform(plat)}
                    className={`relative px-2.5 py-1 font-mono text-xs uppercase tracking-wider transition-colors ${
                      active
                        ? "font-semibold text-zinc-950"
                        : "text-zinc-400 hover:text-white"
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="fees-platform-tab"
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
          )}
        </div>
      </div>

      {error && (
        <div className="border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {/* 4-Column 3D Perspective Fee Strip */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <PerspectiveCard spotlightColor="rgba(255, 255, 255, 0.1)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Handling Fees
            </p>
            <div className="mt-1.5 flex items-baseline justify-between">
              <span className="font-mono text-2xl font-semibold text-white tabular-nums">
                <AnimatedNumber value={feeTotals.handling} formatter={formatINR} />
              </span>
              <span className="font-mono text-xs text-zinc-400 tabular-nums">
                {totalCombinedFees > 0
                  ? `${((feeTotals.handling / totalCombinedFees) * 100).toFixed(1)}%`
                  : "0.0%"}
              </span>
            </div>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(251, 191, 36, 0.14)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Delivery Fees
            </p>
            <div className="mt-1.5 flex items-baseline justify-between">
              <span className="font-mono text-2xl font-semibold text-amber-400 tabular-nums">
                <AnimatedNumber value={feeTotals.delivery} formatter={formatINR} />
              </span>
              <span className="font-mono text-xs text-zinc-400 tabular-nums">
                {totalCombinedFees > 0
                  ? `${((feeTotals.delivery / totalCombinedFees) * 100).toFixed(1)}%`
                  : "0.0%"}
              </span>
            </div>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(244, 63, 94, 0.16)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Surge &amp; Small-Cart
            </p>
            <div className="mt-1.5 flex items-baseline justify-between">
              <span className="font-mono text-2xl font-semibold text-rose-400 tabular-nums">
                <AnimatedNumber value={feeTotals.surge} formatter={formatINR} />
              </span>
              <span className="font-mono text-xs text-zinc-400 tabular-nums">
                {totalCombinedFees > 0
                  ? `${((feeTotals.surge / totalCombinedFees) * 100).toFixed(1)}%`
                  : "0.0%"}
              </span>
            </div>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(16, 185, 129, 0.14)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Discounts Saved
            </p>
            <div className="mt-1.5 flex items-baseline justify-between">
              <span className="font-mono text-2xl font-semibold text-emerald-400 tabular-nums">
                <AnimatedNumber value={feeTotals.discount} formatter={formatINR} />
              </span>
              <span className="font-mono text-[11px] uppercase text-zinc-500">
                offset
              </span>
            </div>
          </div>
        </PerspectiveCard>
      </section>

      {/* Interactive Chart + What-If Simulator */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <section className="border border-[#1e2230] bg-[#0c0e14] xl:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2230] px-4 py-3">
            <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-200">
              {chartMode === "stacked"
                ? `Monthly Surcharge Breakdown (${selectedPlatform})`
                : "Monthly Hidden Fees by Platform"}
            </h2>
            <span className="font-mono text-[11px] text-zinc-500">
              {chartMode === "stacked"
                ? "Handling + Delivery + Surge stacked by month"
                : "Blinkit vs Zepto vs Swiggy total hidden fees"}
            </span>
          </div>

          <div className="h-[340px] w-full p-4">
            {loading ? (
              <div className="flex h-full items-center justify-center font-mono text-xs text-zinc-500">
                Loading fee chart...
              </div>
            ) : stackedChartData.length === 0 ? (
              <div className="flex h-full items-center justify-center font-mono text-xs text-zinc-500">
                No monthly fee data available for this selection.
              </div>
            ) : chartMode === "stacked" ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={stackedChartData}
                  margin={{ top: 12, right: 16, left: 4, bottom: 4 }}
                >
                  <CartesianGrid
                    strokeDasharray="2 2"
                    stroke="#1e2230"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11, fill: "#94a3b8", fontFamily: "monospace" }}
                    axisLine={{ stroke: "#262c3d" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: "#94a3b8", fontFamily: "monospace" }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(val: number) => `₹${val}`}
                  />
                  <Tooltip
                    cursor={{ fill: "rgba(255,255,255,0.04)" }}
                    contentStyle={{
                      backgroundColor: "#080a0f",
                      border: "1px solid #343b52",
                      borderRadius: "0px",
                      fontSize: "12px",
                      fontFamily: "monospace",
                      color: "#f4f4f5",
                    }}
                    formatter={(value) => formatINR(Number(value ?? 0))}
                  />
                  <Legend
                    wrapperStyle={{ fontSize: "11px", fontFamily: "monospace" }}
                  />
                  <Bar
                    dataKey="handling_fee"
                    name="Handling Fee"
                    stackId="fees"
                    fill="#e4e4e7"
                    radius={[0, 0, 0, 0]}
                  />
                  <Bar
                    dataKey="delivery_fee"
                    name="Delivery Fee"
                    stackId="fees"
                    fill="#f59e0b"
                    radius={[0, 0, 0, 0]}
                  />
                  <Bar
                    dataKey="surge_fee"
                    name="Surge Fee"
                    stackId="fees"
                    fill="#f43f5e"
                    radius={[0, 0, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={platformChartData}
                  margin={{ top: 12, right: 16, left: 4, bottom: 4 }}
                >
                  <CartesianGrid
                    strokeDasharray="2 2"
                    stroke="#1e2230"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 11, fill: "#94a3b8", fontFamily: "monospace" }}
                    axisLine={{ stroke: "#262c3d" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: "#94a3b8", fontFamily: "monospace" }}
                    axisLine={false}
                    tickLine={false}
                    tickFormatter={(val: number) => `₹${val}`}
                  />
                  <Tooltip
                    cursor={{ fill: "rgba(255,255,255,0.04)" }}
                    contentStyle={{
                      backgroundColor: "#080a0f",
                      border: "1px solid #343b52",
                      borderRadius: "0px",
                      fontSize: "12px",
                      fontFamily: "monospace",
                      color: "#f4f4f5",
                    }}
                    formatter={(value) => formatINR(Number(value ?? 0))}
                  />
                  <Legend
                    wrapperStyle={{ fontSize: "11px", fontFamily: "monospace" }}
                  />
                  <Bar
                    dataKey="blinkit"
                    name="Blinkit"
                    fill={PLATFORM_META.blinkit.hex}
                    radius={[0, 0, 0, 0]}
                  />
                  <Bar
                    dataKey="zepto"
                    name="Zepto"
                    fill={PLATFORM_META.zepto.hex}
                    radius={[0, 0, 0, 0]}
                  />
                  <Bar
                    dataKey="swiggy"
                    name="Swiggy"
                    fill={PLATFORM_META.swiggy.hex}
                    radius={[0, 0, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </section>

        {/* Interactive Surcharge Switcher Simulator */}
        <section className="flex flex-col justify-between border border-[#1e2230] bg-[#0c0e14] p-5 xl:col-span-4">
          <div>
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#FACC15]">
              Interactive Simulator
            </p>
            <h2 className="mt-1 text-lg font-semibold text-white">
              Fee Reallocation Model
            </h2>
            <p className="mt-1.5 text-xs text-zinc-400">
              Simulate shifting orders from higher-surcharge apps to your lowest-fee platform.
            </p>
          </div>

          {simulator ? (
            <div className="my-6 space-y-5">
              <div className="border border-[#1e2230] bg-[#080a0f] p-4">
                <p className="font-mono text-[10px] uppercase tracking-widest text-zinc-500">
                  Lowest Avg Fee App
                </p>
                <div className="mt-2 flex items-center justify-between">
                  <PlatformBadge platform={simulator.cheapestPlatform} />
                  <span className="font-mono text-sm font-semibold text-white tabular-nums">
                    {formatINR(simulator.cheapestAvg)} / order
                  </span>
                </div>
              </div>

              <div>
                <div className="flex justify-between font-mono text-xs">
                  <span className="text-zinc-400">Order Shift Share</span>
                  <span className="font-semibold text-[#FACC15] tabular-nums">
                    {shiftPct}%
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={5}
                  value={shiftPct}
                  onChange={(e) => setShiftPct(Number(e.target.value))}
                  aria-label="Order shift percentage"
                  className="mt-2 w-full accent-[#FACC15]"
                />
              </div>

              <div className="border border-emerald-500/40 bg-emerald-500/10 p-4">
                <p className="font-mono text-[10px] uppercase tracking-widest text-emerald-300">
                  Projected Fee Savings
                </p>
                <p className="mt-1 font-mono text-2xl font-semibold text-emerald-400 tabular-nums">
                  <AnimatedNumber value={simulator.savings} formatter={formatINR} />
                </p>
              </div>
            </div>
          ) : (
            <div className="my-10 border border-[#1e2230] bg-[#080a0f] p-4 font-mono text-xs text-zinc-500">
              Upload orders across at least 2 platforms to simulate surcharge reallocation.
            </div>
          )}

          <p className="font-mono text-[10px] uppercase tracking-wider text-zinc-500">
            Computed from observed DuckDB order averages
          </p>
        </section>
      </div>

      {/* Platform Comparison Matrix */}
      <section className="border border-[#1e2230] bg-[#0c0e14]">
        <div className="border-b border-[#1e2230] px-4 py-3">
          <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-200">
            Platform Average Hidden Fee Matrix
          </h2>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#1e2230] bg-[#080a0f] font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                <th className="px-4 py-2.5 font-medium">Platform</th>
                <th className="px-4 py-2.5 font-medium text-right">Orders</th>
                <th className="px-4 py-2.5 font-medium text-right">Avg Handling</th>
                <th className="px-4 py-2.5 font-medium text-right">Avg Delivery</th>
                <th className="px-4 py-2.5 font-medium text-right">Avg Surge</th>
                <th className="px-4 py-2.5 font-medium text-right">
                  Avg Hidden / Order
                </th>
                <th className="px-4 py-2.5 font-medium text-right">Drain %</th>
                <th className="px-4 py-2.5 font-medium text-right">Total Hidden</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2230]">
              {platformComparison.map((row) => (
                <tr key={row.platform} className="hover:bg-[#121622]">
                  <td className="px-4 py-3">
                    <PlatformBadge platform={row.platform} />
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-zinc-300 tabular-nums">
                    {row.orders}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-zinc-300 tabular-nums">
                    {formatINR(row.avgHandling)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-amber-400 tabular-nums">
                    {formatINR(row.avgDelivery)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-rose-400 tabular-nums">
                    {formatINR(row.avgSurge)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-rose-400 tabular-nums">
                    <div className="inline-flex flex-col items-end">
                      <span>{formatINR(row.avgHidden)}</span>
                      <span className="mt-1 block h-1 w-16 bg-[#1a1f2e]">
                        <span
                          className="block h-full bg-rose-500"
                          style={{ width: `${row.barWidth}%` }}
                        />
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-zinc-300 tabular-nums">
                    {row.feeDrainPct.toFixed(1)}%
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-white tabular-nums">
                    {formatINR(row.totalHidden)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
