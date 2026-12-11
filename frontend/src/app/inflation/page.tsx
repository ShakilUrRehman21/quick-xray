"use client";

import { Fragment, useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnimatedNumber } from "@/components/AnimatedNumber";
import { useLedger } from "@/components/LedgerContext";
import { PerspectiveCard } from "@/components/PerspectiveCard";
import { PlatformBadge } from "@/components/PlatformBadge";
import { fetchInflationStats } from "@/lib/api";
import { formatINR, formatShortDate, PLATFORM_META } from "@/lib/format";
import type { InflationItem } from "@/lib/types";

type DirectionFilter = "all" | "hikes" | "drops";
type SortKey = "pct_change" | "purchase_count" | "latest_unit_price";

export default function InflationPage() {
  const { orders } = useLedger();
  const [items, setItems] = useState<InflationItem[]>([]);
  const [search, setSearch] = useState("");
  const [direction, setDirection] = useState<DirectionFilter>("all");
  const [sortBy, setSortBy] = useState<SortKey>("pct_change");
  const [expandedItem, setExpandedItem] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchInflationStats()
      .then((data) => {
        if (!active) return;
        setItems(data);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load inflation analytics."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [orders]);

  const summary = useMemo(() => {
    if (items.length === 0) {
      return {
        avgDrift: 0,
        steepest: null as InflationItem | null,
        bestDrop: null as InflationItem | null,
      };
    }
    const avgDrift =
      items.reduce((acc, i) => acc + i.pct_change, 0) / items.length;
    const sorted = [...items].sort((a, b) => b.pct_change - a.pct_change);
    return {
      avgDrift,
      steepest: sorted[0] ?? null,
      bestDrop: sorted[sorted.length - 1] ?? null,
    };
  }, [items]);

  const filteredSorted = useMemo(() => {
    const query = search.trim().toLowerCase();
    return items
      .filter((item) => {
        if (query && !item.canonical_name.toLowerCase().includes(query)) {
          return false;
        }
        if (direction === "hikes" && item.pct_change <= 0) return false;
        if (direction === "drops" && item.pct_change > 0) return false;
        return true;
      })
      .sort((a, b) => b[sortBy] - a[sortBy]);
  }, [items, search, direction, sortBy]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#1e2230] pb-4">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-[#C084FC]">
            Unit Price Drift
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
            Personal Inflation Tracker
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center border border-[#262c3d] bg-[#080a0f] p-0.5">
            {(
              [
                ["all", "All"],
                ["hikes", "Price Hikes"],
                ["drops", "Drops / Flat"],
              ] as const
            ).map(([key, label]) => {
              const active = direction === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => setDirection(key)}
                  className={`relative px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider transition-colors ${
                    active
                      ? "font-semibold text-zinc-950"
                      : "text-zinc-400 hover:text-white"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="inflation-filter-tab"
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

          <select
            aria-label="Sort inflation items"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortKey)}
            className="border border-[#262c3d] bg-[#080a0f] px-2.5 py-1.5 font-mono text-xs text-zinc-200 focus:border-zinc-400 focus:outline-none"
          >
            <option value="pct_change">Sort: Highest % Change</option>
            <option value="purchase_count">Sort: Most Purchased</option>
            <option value="latest_unit_price">Sort: Latest Price</option>
          </select>

          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search canonical items..."
              className="w-full border border-[#262c3d] bg-[#080a0f] py-1.5 pl-9 pr-3 font-mono text-xs text-white placeholder:text-zinc-500 focus:border-zinc-400 focus:outline-none"
            />
          </div>
        </div>
      </div>

      {error && (
        <div className="border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {/* 4-Column 3D Perspective Summary */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <PerspectiveCard spotlightColor="rgba(192, 132, 252, 0.16)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Repeat Staples Tracked
            </p>
            <p className="mt-1.5 font-mono text-2xl font-semibold text-white tabular-nums">
              <AnimatedNumber
                value={items.length}
                formatter={(v) => String(Math.round(v))}
              />
            </p>
            <p className="mt-1 font-mono text-[11px] text-zinc-500">
              Items purchased 2+ times
            </p>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(244, 63, 94, 0.16)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Avg Basket Drift
            </p>
            <p
              className={`mt-1.5 font-mono text-2xl font-semibold tabular-nums ${
                summary.avgDrift > 0 ? "text-rose-400" : "text-emerald-400"
              }`}
            >
              {summary.avgDrift > 0 ? "+" : ""}
              <AnimatedNumber
                value={summary.avgDrift}
                formatter={(v) => `${v.toFixed(2)}%`}
              />
            </p>
            <p className="mt-1 font-mono text-[11px] text-zinc-500">
              Mean unit price movement
            </p>
          </div>
        </PerspectiveCard>

        <PerspectiveCard
          spotlightColor="rgba(244, 63, 94, 0.2)"
          onClick={() =>
            summary.steepest && setExpandedItem(summary.steepest.canonical_name)
          }
        >
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Steepest Hike
            </p>
            <p className="mt-1.5 truncate font-medium capitalize text-white">
              {summary.steepest ? summary.steepest.canonical_name : "--"}
            </p>
            <p className="mt-1 font-mono text-xs font-semibold text-rose-400 tabular-nums">
              {summary.steepest
                ? `+${summary.steepest.pct_change.toFixed(2)}% (click to inspect)`
                : "No data"}
            </p>
          </div>
        </PerspectiveCard>

        <PerspectiveCard
          spotlightColor="rgba(16, 185, 129, 0.16)"
          onClick={() =>
            summary.bestDrop && setExpandedItem(summary.bestDrop.canonical_name)
          }
        >
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-400">
              Lowest Drift / Drop
            </p>
            <p className="mt-1.5 truncate font-medium capitalize text-white">
              {summary.bestDrop ? summary.bestDrop.canonical_name : "--"}
            </p>
            <p className="mt-1 font-mono text-xs font-semibold text-emerald-400 tabular-nums">
              {summary.bestDrop
                ? `${summary.bestDrop.pct_change > 0 ? "+" : ""}${summary.bestDrop.pct_change.toFixed(2)}%`
                : "No data"}
            </p>
          </div>
        </PerspectiveCard>
      </section>

      <section className="border border-[#1e2230] bg-[#0c0e14]">
        <div className="flex items-center justify-between border-b border-[#1e2230] px-4 py-3">
          <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-200">
            Repeat Purchases ({filteredSorted.length})
          </h2>
          <span className="font-mono text-[11px] text-zinc-500">
            Click any row to inspect unit price trajectory across platforms
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#1e2230] bg-[#080a0f] font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                <th className="w-8 px-3 py-2.5" />
                <th className="px-4 py-2.5 font-medium">Canonical Item</th>
                <th className="px-4 py-2.5 font-medium text-right">Purchases</th>
                <th className="px-4 py-2.5 font-medium text-right">First Price</th>
                <th className="px-4 py-2.5 font-medium text-right">Latest Price</th>
                <th className="px-4 py-2.5 font-medium text-right">% Change</th>
                <th className="px-4 py-2.5 font-medium">Cheapest Platform</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2230]">
              {loading ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-4 py-10 text-center font-mono text-xs text-zinc-500"
                  >
                    Loading repeat purchase history...
                  </td>
                </tr>
              ) : filteredSorted.length === 0 ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-4 py-10 text-center font-mono text-xs text-zinc-500"
                  >
                    No repeat items (2+ purchases) match your filter.
                  </td>
                </tr>
              ) : (
                filteredSorted.map((item) => {
                  const isOpen = expandedItem === item.canonical_name;
                  const isInflation = item.pct_change > 0;
                  const chartPoints = item.history.map((h) => ({
                    ...h,
                    label: `${formatShortDate(h.date)} (${PLATFORM_META[h.platform].label})`,
                  }));

                  return (
                    <Fragment key={item.canonical_name}>
                      <tr
                        onClick={() =>
                          setExpandedItem(isOpen ? null : item.canonical_name)
                        }
                        className="cursor-pointer hover:bg-[#121622]"
                      >
                        <td className="px-3 py-3 text-zinc-500">
                          {isOpen ? (
                            <ChevronDown className="h-4 w-4 text-white" />
                          ) : (
                            <ChevronRight className="h-4 w-4" />
                          )}
                        </td>
                        <td className="px-4 py-3 font-medium capitalize text-white">
                          {item.canonical_name}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-zinc-300 tabular-nums">
                          {item.purchase_count}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-zinc-400 tabular-nums">
                          {formatINR(item.first_unit_price)}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-white tabular-nums">
                          {formatINR(item.latest_unit_price)}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <span
                            className={`inline-flex items-center border px-2 py-0.5 font-mono text-xs font-medium tabular-nums ${
                              isInflation
                                ? "border-rose-500/40 bg-rose-500/10 text-rose-400"
                                : "border-emerald-500/40 bg-emerald-500/10 text-emerald-400"
                            }`}
                          >
                            {item.pct_change > 0 ? "+" : ""}
                            {item.pct_change.toFixed(2)}%
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <PlatformBadge platform={item.cheapest_platform} />
                        </td>
                      </tr>

                      <AnimatePresence initial={false}>
                        {isOpen && (
                          <tr className="bg-[#080a0f]">
                            <td colSpan={7} className="border-t border-[#1e2230] p-4">
                              <motion.div
                                initial={{ opacity: 0, y: -6 }}
                                animate={{ opacity: 1, y: 0 }}
                                exit={{ opacity: 0, y: -6 }}
                                transition={{ duration: 0.16 }}
                                className="grid grid-cols-1 gap-4 lg:grid-cols-3"
                              >
                                <div className="border border-[#1e2230] bg-[#0c0e14] p-3 lg:col-span-2">
                                  <div className="mb-2 flex items-center justify-between">
                                    <p className="font-mono text-[11px] font-semibold uppercase tracking-widest text-zinc-300">
                                      Unit Price Trajectory ({item.canonical_name})
                                    </p>
                                    <span className="font-mono text-[10px] text-zinc-500">
                                      Baseline = {formatINR(item.first_unit_price)}
                                    </span>
                                  </div>
                                  <div className="h-56 w-full">
                                    <ResponsiveContainer width="100%" height="100%">
                                      <LineChart
                                        data={chartPoints}
                                        margin={{
                                          top: 8,
                                          right: 16,
                                          left: 4,
                                          bottom: 4,
                                        }}
                                      >
                                        <CartesianGrid
                                          strokeDasharray="2 2"
                                          stroke="#1e2230"
                                          vertical={false}
                                        />
                                        <ReferenceLine
                                          y={item.first_unit_price}
                                          stroke="#475569"
                                          strokeDasharray="4 4"
                                        />
                                        <XAxis
                                          dataKey="label"
                                          tick={{
                                            fontSize: 10,
                                            fill: "#94a3b8",
                                            fontFamily: "monospace",
                                          }}
                                          axisLine={{ stroke: "#262c3d" }}
                                          tickLine={false}
                                        />
                                        <YAxis
                                          domain={["auto", "auto"]}
                                          tick={{
                                            fontSize: 11,
                                            fill: "#94a3b8",
                                            fontFamily: "monospace",
                                          }}
                                          axisLine={false}
                                          tickLine={false}
                                          tickFormatter={(val: number) => `₹${val}`}
                                        />
                                        <Tooltip
                                          contentStyle={{
                                            backgroundColor: "#080a0f",
                                            border: "1px solid #343b52",
                                            borderRadius: "0px",
                                            fontSize: "12px",
                                            fontFamily: "monospace",
                                            color: "#f4f4f5",
                                          }}
                                          formatter={(value) =>
                                            formatINR(Number(value ?? 0))
                                          }
                                        />
                                        <Line
                                          type="linear"
                                          dataKey="unit_price"
                                          name="Unit Price"
                                          stroke="#f4f4f5"
                                          strokeWidth={2}
                                          dot={(dotProps) => {
                                            const point = dotProps.payload as {
                                              platform: keyof typeof PLATFORM_META;
                                            };
                                            const fill =
                                              PLATFORM_META[point.platform]
                                                ?.hex ?? "#f4f4f5";
                                            return (
                                              <rect
                                                key={dotProps.index}
                                                x={(dotProps.cx ?? 0) - 4}
                                                y={(dotProps.cy ?? 0) - 4}
                                                width={8}
                                                height={8}
                                                fill={fill}
                                                stroke="#080a0f"
                                                strokeWidth={1.5}
                                              />
                                            );
                                          }}
                                          activeDot={{ r: 5 }}
                                        />
                                      </LineChart>
                                    </ResponsiveContainer>
                                  </div>
                                </div>

                                <div className="border border-[#1e2230] bg-[#0c0e14]">
                                  <div className="border-b border-[#1e2230] bg-[#121622] px-3 py-2 font-mono text-[11px] font-semibold uppercase tracking-widest text-white">
                                    Purchase Ledger
                                  </div>
                                  <div className="divide-y divide-[#1e2230]">
                                    {item.history.map((point, idx) => (
                                      <div
                                        key={`${point.date}-${point.platform}-${idx}`}
                                        className="flex items-center justify-between px-3 py-2.5 text-xs"
                                      >
                                        <div className="flex items-center gap-2">
                                          <span className="font-mono text-zinc-400 tabular-nums">
                                            {formatShortDate(point.date)}
                                          </span>
                                          <PlatformBadge
                                            platform={point.platform}
                                          />
                                        </div>
                                        <span className="font-mono font-semibold text-white tabular-nums">
                                          {formatINR(point.unit_price)}
                                        </span>
                                      </div>
                                    ))}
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
