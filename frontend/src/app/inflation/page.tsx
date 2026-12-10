"use client";

import { Fragment, useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Search } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { PlatformBadge } from "@/components/PlatformBadge";
import { fetchInflationStats } from "@/lib/api";
import { formatINR, formatShortDate, PLATFORM_META } from "@/lib/format";
import type { InflationItem } from "@/lib/types";

export default function InflationPage() {
  const [items, setItems] = useState<InflationItem[]>([]);
  const [search, setSearch] = useState("");
  const [expandedItem, setExpandedItem] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchInflationStats();
        setItems(data);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load inflation analytics."
        );
      } finally {
        setLoading(false);
      }
    }
    void load();
  }, []);

  const filteredSorted = useMemo(() => {
    const query = search.trim().toLowerCase();
    return items
      .filter((item) =>
        query ? item.canonical_name.toLowerCase().includes(query) : true
      )
      .sort((a, b) => b.pct_change - a.pct_change);
  }, [items, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-zinc-200 pb-4">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
            Unit Price Drift
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-zinc-950">
            Personal Inflation Tracker
          </h1>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search canonical items..."
            className="w-full border border-zinc-300 bg-white py-1.5 pl-9 pr-3 font-mono text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-950 focus:outline-none"
          />
        </div>
      </div>

      {error && (
        <div className="border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <section className="border border-zinc-200 bg-white">
        <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-3">
          <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-700">
            Repeat Purchases ({filteredSorted.length})
          </h2>
          <span className="font-mono text-[11px] text-zinc-500">
            Sorted by highest % price change; click a row to inspect history
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-zinc-200 bg-zinc-50 font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                <th className="w-8 px-3 py-2.5" />
                <th className="px-4 py-2.5 font-medium">Canonical Item</th>
                <th className="px-4 py-2.5 font-medium text-right">Purchases</th>
                <th className="px-4 py-2.5 font-medium text-right">First Price</th>
                <th className="px-4 py-2.5 font-medium text-right">Latest Price</th>
                <th className="px-4 py-2.5 font-medium text-right">% Change</th>
                <th className="px-4 py-2.5 font-medium">Cheapest Platform</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200">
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
                        className="cursor-pointer hover:bg-zinc-50"
                      >
                        <td className="px-3 py-3 text-zinc-500">
                          {isOpen ? (
                            <ChevronDown className="h-4 w-4" />
                          ) : (
                            <ChevronRight className="h-4 w-4" />
                          )}
                        </td>
                        <td className="px-4 py-3 font-medium capitalize text-zinc-950">
                          {item.canonical_name}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 tabular-nums">
                          {item.purchase_count}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 tabular-nums">
                          {formatINR(item.first_unit_price)}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-zinc-950 tabular-nums">
                          {formatINR(item.latest_unit_price)}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <span
                            className={`inline-flex items-center border px-2 py-0.5 font-mono text-xs font-medium tabular-nums ${
                              isInflation
                                ? "border-red-300 bg-red-50 text-red-700"
                                : "border-emerald-300 bg-emerald-50 text-emerald-700"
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

                      {isOpen && (
                        <tr className="bg-zinc-50">
                          <td colSpan={7} className="border-t border-zinc-200 p-4">
                            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                              <div className="border border-zinc-200 bg-white p-3 lg:col-span-2">
                                <p className="mb-2 font-mono text-[11px] font-semibold uppercase tracking-widest text-zinc-600">
                                  Unit Price Trajectory ({item.canonical_name})
                                </p>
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
                                        stroke="#e4e4e7"
                                        vertical={false}
                                      />
                                      <XAxis
                                        dataKey="label"
                                        tick={{
                                          fontSize: 10,
                                          fill: "#52525b",
                                          fontFamily: "monospace",
                                        }}
                                        axisLine={{ stroke: "#d4d4d8" }}
                                        tickLine={false}
                                      />
                                      <YAxis
                                        domain={["auto", "auto"]}
                                        tick={{
                                          fontSize: 11,
                                          fill: "#52525b",
                                          fontFamily: "monospace",
                                        }}
                                        axisLine={false}
                                        tickLine={false}
                                        tickFormatter={(val: number) => `₹${val}`}
                                      />
                                      <Tooltip
                                        contentStyle={{
                                          backgroundColor: "#ffffff",
                                          border: "1px solid #18181b",
                                          borderRadius: "0px",
                                          fontSize: "12px",
                                          fontFamily: "monospace",
                                        }}
                                        formatter={(value) =>
                                          formatINR(Number(value ?? 0))
                                        }
                                      />
                                      <Line
                                        type="linear"
                                        dataKey="unit_price"
                                        name="Unit Price"
                                        stroke="#18181b"
                                        strokeWidth={2}
                                        dot={{
                                          r: 4,
                                          fill: "#18181b",
                                          strokeWidth: 0,
                                        }}
                                        activeDot={{ r: 5 }}
                                      />
                                    </LineChart>
                                  </ResponsiveContainer>
                                </div>
                              </div>

                              <div className="border border-zinc-200 bg-white">
                                <div className="border-b border-zinc-200 px-3 py-2 font-mono text-[11px] font-semibold uppercase tracking-widest text-zinc-600">
                                  Purchase Ledger
                                </div>
                                <div className="divide-y divide-zinc-200">
                                  {item.history.map((point, idx) => (
                                    <div
                                      key={`${point.date}-${point.platform}-${idx}`}
                                      className="flex items-center justify-between px-3 py-2 text-xs"
                                    >
                                      <div className="flex items-center gap-2">
                                        <span className="font-mono text-zinc-600 tabular-nums">
                                          {formatShortDate(point.date)}
                                        </span>
                                        <PlatformBadge platform={point.platform} />
                                      </div>
                                      <span className="font-mono font-semibold text-zinc-950 tabular-nums">
                                        {formatINR(point.unit_price)}
                                      </span>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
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
