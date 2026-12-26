"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Legend,
} from "recharts";
import { useLedger } from "@/components/LedgerContext";
import {
  EmptyState,
  FeeBreakdown,
  Loading,
  PageHeader,
  chartTooltip,
} from "@/components/Design";
import { PlatformBadge } from "@/components/PlatformBadge";
import { formatINR, formatMonthLabel } from "@/lib/format";
import type { Platform } from "@/lib/types";

export default function FeesPage() {
  const { platforms, monthlyFees, loading, setUploadOpen, stats } = useLedger();
  const [selection, setSelection] = useState<Platform | "all">("all");
  const [mode, setMode] = useState<"fees" | "platforms">("fees");
  const [shift, setShift] = useState(100);
  const rows = platforms.filter(
    (p) => selection === "all" || selection === p.platform,
  );
  const sums = rows.reduce(
    (a, p) => ({
      handling: a.handling + p.handling,
      delivery: a.delivery + p.delivery,
      surge: a.surge + p.surge,
      discount: a.discount + p.discount,
      count: a.count + p.count,
      spend: a.spend + p.spend,
    }),
    { handling: 0, delivery: 0, surge: 0, discount: 0, count: 0, spend: 0 },
  );
  const total = sums.handling + sums.delivery + sums.surge;
  const chart = useMemo(() => {
    const byMonth = new Map<
      string,
      {
        month: string;
        label: string;
        handling: number;
        delivery: number;
        surge: number;
        blinkit: number;
        zepto: number;
        swiggy: number;
      }
    >();
    for (const f of monthlyFees) {
      if (mode === "fees" && selection !== "all" && selection !== f.platform)
        continue;
      const r = byMonth.get(f.month) ?? {
        month: f.month,
        label: formatMonthLabel(f.month),
        handling: 0,
        delivery: 0,
        surge: 0,
        blinkit: 0,
        zepto: 0,
        swiggy: 0,
      };
      r.handling += f.handling_fee;
      r.delivery += f.delivery_fee;
      r.surge += f.surge_fee;
      r[f.platform] += f.handling_fee + f.delivery_fee + f.surge_fee;
      byMonth.set(f.month, r);
    }
    return Array.from(byMonth.values()).sort((a, b) =>
      a.month.localeCompare(b.month),
    );
  }, [monthlyFees, mode, selection]);
  const comparison = platforms
    .map((p) => ({
      ...p,
      fees: p.handling + p.delivery + p.surge,
      avg: p.count ? (p.handling + p.delivery + p.surge) / p.count : 0,
    }))
    .sort((a, b) => a.avg - b.avg);
  const cheapest = comparison[0];
  const allFees = comparison.reduce((a, p) => a + p.fees, 0);
  const allCount = comparison.reduce((a, p) => a + p.count, 0);
  const saving = cheapest
    ? (Math.max(0, allFees - cheapest.avg * allCount) * shift) / 100
    : 0;
  return (
    <>
      <PageHeader
        title="The extra cost."
        description="See the fees added to your grocery basket, separate from product prices."
      />
      {loading ? (
        <Loading />
      ) : platforms.length === 0 ? (
        <EmptyState
          title="No verified fees yet"
          description="Import receipts and verify any flagged amounts to compare fees."
          action={
            <button
              className="qx-btn primary"
              onClick={() => setUploadOpen(true)}
            >
              Import receipts
            </button>
          }
        />
      ) : (
        <>
          {!!stats?.needs_review_count && (
            <p className="qx-sub mb-4">Only verified receipts are included.</p>
          )}
          <div className="flex flex-wrap items-center gap-2 mb-5">
            <div className="qx-segments">
              {(["all", "blinkit", "zepto", "swiggy"] as const).map((p) => (
                <button
                  key={p}
                  className={selection === p ? "active" : ""}
                  onClick={() => {
                    setSelection(p);
                    setMode("fees");
                  }}
                >
                  {p === "all"
                    ? "All apps"
                    : p === "swiggy"
                      ? "Swiggy"
                      : p === "zepto"
                        ? "Zepto"
                        : "Blinkit"}
                </button>
              ))}
            </div>
          </div>
          <div className="qx-summary-grid">
            <div className="qx-panel qx-summary-item">
              <div className="qx-sub">Extra fees paid</div>
              <div className="value text-[#c54e34]">{formatINR(total)}</div>
              <div className="qx-small">
                {sums.spend ? ((total / sums.spend) * 100).toFixed(1) : "0"}% of
                amount paid
              </div>
            </div>
            <div className="qx-panel qx-summary-item">
              <div className="qx-sub">Average extra fee</div>
              <div className="value">
                {formatINR(sums.count ? total / sums.count : 0)}
              </div>
              <div className="qx-small">Per verified receipt</div>
            </div>
            <div className="qx-panel qx-summary-item">
              <div className="qx-sub">Discounts</div>
              <div className="value">{formatINR(sums.discount)}</div>
              <div className="qx-small">Recorded separately from fees</div>
            </div>
          </div>
          <div className="qx-two-col mb-6">
            <section className="qx-panel qx-panel-section">
              <div className="qx-panel-head">
                <div>
                  <h2>Fee history</h2>
                  <p className="qx-sub">Monthly charges</p>
                </div>
                <div className="qx-segments">
                  <button
                    className={mode === "fees" ? "active" : ""}
                    onClick={() => setMode("fees")}
                  >
                    By fee
                  </button>
                  <button
                    className={mode === "platforms" ? "active" : ""}
                    onClick={() => {
                      setMode("platforms");
                      setSelection("all");
                    }}
                  >
                    By app
                  </button>
                </div>
              </div>
              <div className="qx-chart">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={chart}
                    margin={{ top: 10, left: -15, right: 10, bottom: 5 }}
                  >
                    <CartesianGrid
                      vertical={false}
                      stroke="#dedfd5"
                      strokeDasharray="3 4"
                    />
                    <XAxis
                      dataKey="label"
                      axisLine={false}
                      tickLine={false}
                      tick={{ fontSize: 11, fill: "#68736a" }}
                    />
                    <YAxis
                      axisLine={false}
                      tickLine={false}
                      tick={{ fontSize: 11, fill: "#68736a" }}
                    />
                    <Tooltip
                      contentStyle={chartTooltip}
                      formatter={(v) => formatINR(Number(v))}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    {mode === "fees" ? (
                      <>
                        <Bar
                          dataKey="delivery"
                          name="Delivery"
                          stackId="fees"
                          fill="#47725e"
                        />
                        <Bar
                          dataKey="handling"
                          name="Handling"
                          stackId="fees"
                          fill="#a4b898"
                        />
                        <Bar
                          dataKey="surge"
                          name="Surge"
                          stackId="fees"
                          fill="#c54e34"
                          radius={[3, 3, 0, 0]}
                        />
                      </>
                    ) : (
                      <>
                        <Bar
                          dataKey="blinkit"
                          name="Blinkit"
                          fill="#d5af41"
                          radius={[3, 3, 0, 0]}
                        />
                        <Bar
                          dataKey="zepto"
                          name="Zepto"
                          fill="#8b70ad"
                          radius={[3, 3, 0, 0]}
                        />
                        <Bar
                          dataKey="swiggy"
                          name="Swiggy"
                          fill="#c87945"
                          radius={[3, 3, 0, 0]}
                        />
                      </>
                    )}
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
            <section className="qx-panel qx-panel-section">
              <h2>Where the fees go</h2>
              <p className="qx-fee-figure !mt-5 !mb-5">{formatINR(total)}</p>
              <FeeBreakdown {...sums} />
              <p className="qx-small mt-5">
                Handling, delivery and surge fees extracted from verified
                receipts.
              </p>
            </section>
          </div>
          <section className="qx-panel mb-6">
            <div className="qx-panel-section">
              <h2>App comparison</h2>
              <p className="qx-sub mt-1">
                Average fees per receipt, from your own purchase history.
              </p>
            </div>
            <div className="qx-table-wrap">
              <table className="qx-table">
                <thead>
                  <tr>
                    <th>App</th>
                    <th className="right">Receipts</th>
                    <th className="right">Delivery avg.</th>
                    <th className="right">Handling avg.</th>
                    <th className="right">Surge avg.</th>
                    <th className="right">Avg. fees</th>
                  </tr>
                </thead>
                <tbody>
                  {comparison.map((p) => (
                    <tr key={p.platform}>
                      <td>
                        <PlatformBadge platform={p.platform} />
                      </td>
                      <td className="right">{p.count}</td>
                      <td className="right">
                        {formatINR(p.delivery / p.count)}
                      </td>
                      <td className="right">
                        {formatINR(p.handling / p.count)}
                      </td>
                      <td className="right">{formatINR(p.surge / p.count)}</td>
                      <td className="right font-semibold">
                        {formatINR(p.avg)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          {comparison.length > 1 && (
            <section className="qx-panel qx-panel-section">
              <div className="qx-panel-head">
                <div>
                  <h2>What if you paid lower fees?</h2>
                  <p className="qx-sub">
                    Hypothetical fee-only scenario based on past averages.
                  </p>
                </div>
              </div>
              <div className="qx-two-col">
                <div>
                  <label className="qx-field">
                    Shift {shift}% of higher-fee orders to{" "}
                    {cheapest?.platform === "swiggy"
                      ? "Swiggy"
                      : cheapest?.platform === "zepto"
                        ? "Zepto"
                        : "Blinkit"}
                    <input
                      type="range"
                      min={0}
                      max={100}
                      step={5}
                      value={shift}
                      onChange={(e) => setShift(Number(e.target.value))}
                      className="w-full accent-[#47725e] mt-2"
                    />
                  </label>
                  <p className="qx-small mt-3">
                    Assumes order frequency and the observed average fees remain
                    unchanged. Does not include item prices or offers.
                  </p>
                </div>
                <div className="bg-[#e9ede2] rounded-lg p-5">
                  <p className="qx-small">
                    Estimated historical fee difference
                  </p>
                  <p className="qx-number text-3xl mt-2">{formatINR(saving)}</p>
                </div>
              </div>
            </section>
          )}
        </>
      )}
    </>
  );
}
