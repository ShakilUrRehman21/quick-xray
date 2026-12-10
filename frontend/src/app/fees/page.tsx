"use client";

import { useEffect, useMemo, useState } from "react";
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
import { PlatformBadge } from "@/components/PlatformBadge";
import { fetchMonthlyFees, fetchOrders } from "@/lib/api";
import { formatINR, formatMonthLabel } from "@/lib/format";
import type { MonthlyFeeStat, ParsedOrder, Platform } from "@/lib/types";

const PLATFORMS: Platform[] = ["blinkit", "zepto", "swiggy"];

export default function FeesPage() {
  const [monthlyStats, setMonthlyStats] = useState<MonthlyFeeStat[]>([]);
  const [orders, setOrders] = useState<ParsedOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [feesData, ordersData] = await Promise.all([
          fetchMonthlyFees(),
          fetchOrders(),
        ]);
        setMonthlyStats(feesData);
        setOrders(ordersData);
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Failed to load fee analytics."
        );
      } finally {
        setLoading(false);
      }
    }
    void load();
  }, []);

  const chartData = useMemo(() => {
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

    for (const row of monthlyStats) {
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
  }, [monthlyStats]);

  const platformComparison = useMemo(() => {
    return PLATFORMS.map((platform) => {
      const pOrders = orders.filter((o) => o.platform === platform);
      const count = pOrders.length;
      const totalHandling = pOrders.reduce((acc, o) => acc + o.handling_fee, 0);
      const totalDelivery = pOrders.reduce((acc, o) => acc + o.delivery_fee, 0);
      const totalSurge = pOrders.reduce((acc, o) => acc + o.surge_fee, 0);
      const totalDiscount = pOrders.reduce((acc, o) => acc + o.discount, 0);
      const totalHidden = totalHandling + totalDelivery + totalSurge;

      return {
        platform,
        orders: count,
        avgHandling: count > 0 ? totalHandling / count : 0,
        avgDelivery: count > 0 ? totalDelivery / count : 0,
        avgSurge: count > 0 ? totalSurge / count : 0,
        avgHidden: count > 0 ? totalHidden / count : 0,
        totalDiscount,
        totalHidden,
      };
    });
  }, [orders]);

  return (
    <div className="space-y-6">
      <div className="border-b border-zinc-200 pb-4">
        <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
          Fee Decomposition
        </p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-zinc-950">
          Hidden Fee X-Ray
        </h1>
      </div>

      {error && (
        <div className="border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Stacked Bar Chart */}
      <section className="border border-zinc-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 px-4 py-3">
          <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-700">
            Monthly Surcharge Breakdown (INR)
          </h2>
          <span className="font-mono text-[11px] text-zinc-500">
            Handling + Delivery + Surge stacked by month
          </span>
        </div>

        <div className="h-[340px] w-full p-4">
          {loading ? (
            <div className="flex h-full items-center justify-center font-mono text-xs text-zinc-500">
              Loading fee chart...
            </div>
          ) : chartData.length === 0 ? (
            <div className="flex h-full items-center justify-center font-mono text-xs text-zinc-500">
              No monthly fee data available yet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={chartData}
                margin={{ top: 12, right: 16, left: 4, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="2 2" stroke="#e4e4e7" vertical={false} />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 11, fill: "#52525b", fontFamily: "monospace" }}
                  axisLine={{ stroke: "#d4d4d8" }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: "#52525b", fontFamily: "monospace" }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(val: number) => `₹${val}`}
                />
                <Tooltip
                  cursor={{ fill: "#f4f4f5" }}
                  contentStyle={{
                    backgroundColor: "#ffffff",
                    border: "1px solid #18181b",
                    borderRadius: "0px",
                    fontSize: "12px",
                    fontFamily: "monospace",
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
                  fill="#18181b"
                  radius={[0, 0, 0, 0]}
                />
                <Bar
                  dataKey="delivery_fee"
                  name="Delivery Fee"
                  stackId="fees"
                  fill="#d97706"
                  radius={[0, 0, 0, 0]}
                />
                <Bar
                  dataKey="surge_fee"
                  name="Surge Fee"
                  stackId="fees"
                  fill="#dc2626"
                  radius={[0, 0, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </section>

      {/* Platform Comparison Table */}
      <section className="border border-zinc-200 bg-white">
        <div className="border-b border-zinc-200 px-4 py-3">
          <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-700">
            Platform Average Hidden Fee Comparison
          </h2>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-zinc-200 bg-zinc-50 font-mono text-[11px] uppercase tracking-wider text-zinc-500">
                <th className="px-4 py-2.5 font-medium">Platform</th>
                <th className="px-4 py-2.5 font-medium text-right">Orders</th>
                <th className="px-4 py-2.5 font-medium text-right">Avg Handling</th>
                <th className="px-4 py-2.5 font-medium text-right">Avg Delivery</th>
                <th className="px-4 py-2.5 font-medium text-right">Avg Surge</th>
                <th className="px-4 py-2.5 font-medium text-right">
                  Avg Hidden / Order
                </th>
                <th className="px-4 py-2.5 font-medium text-right">Total Discounts</th>
                <th className="px-4 py-2.5 font-medium text-right">Total Hidden</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200">
              {platformComparison.map((row) => (
                <tr key={row.platform} className="hover:bg-zinc-50">
                  <td className="px-4 py-3">
                    <PlatformBadge platform={row.platform} />
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-zinc-800 tabular-nums">
                    {row.orders}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 tabular-nums">
                    {formatINR(row.avgHandling)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 tabular-nums">
                    {formatINR(row.avgDelivery)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-zinc-700 tabular-nums">
                    {formatINR(row.avgSurge)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-red-700 tabular-nums">
                    {formatINR(row.avgHidden)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-emerald-700 tabular-nums">
                    {formatINR(row.totalDiscount)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-xs font-semibold text-zinc-950 tabular-nums">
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
