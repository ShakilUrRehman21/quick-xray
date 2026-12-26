"use client";

import { Fragment, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Search, TrendingUp } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useLedger } from "@/components/LedgerContext";
import {
  EmptyState,
  Loading,
  PageHeader,
  chartTooltip,
} from "@/components/Design";
import { PlatformBadge } from "@/components/PlatformBadge";
import { formatINR, formatShortDate } from "@/lib/format";

export default function InflationPage() {
  const { inflationItems: items, loading, setUploadOpen } = useLedger();
  const [query, setQuery] = useState("");
  const [direction, setDirection] = useState<"all" | "up" | "down">("all");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [sort, setSort] = useState<"change" | "name">("change");
  const matching = useMemo(
    () =>
      items
        .filter(
          (i) =>
            i.canonical_name.toLowerCase().includes(query.toLowerCase()) &&
            (direction === "all" ||
              (direction === "up" ? i.pct_change > 0 : i.pct_change <= 0)),
        )
        .sort((a, b) =>
          sort === "name"
            ? a.canonical_name.localeCompare(b.canonical_name)
            : b.pct_change - a.pct_change,
        ),
    [items, query, direction, sort],
  );
  const avg = items.length
    ? items.reduce((a, i) => a + i.pct_change, 0) / items.length
    : 0;
  return (
    <>
      <PageHeader
        title="Price history."
        description="Follow repeat purchases at comparable pack sizes. Prices below are normalized per litre, kilogram, piece or item."
      />
      {loading ? (
        <Loading />
      ) : items.length === 0 ? (
        <EmptyState
          title="No repeat purchases yet"
          description="Import and verify two receipts containing the same product to see its price history."
          icon={<TrendingUp size={23} />}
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
          <div className="qx-summary-grid">
            <div className="qx-panel qx-summary-item">
              <div className="qx-sub">Repeat products</div>
              <div className="value">{items.length}</div>
              <div className="qx-small">2 or more verified purchases</div>
            </div>
            <div className="qx-panel qx-summary-item">
              <div className="qx-sub">Average product change</div>
              <div
                className="value"
                style={{ color: avg > 0 ? "var(--accent)" : "#47725e" }}
              >
                {avg > 0 ? "+" : ""}
                {avg.toFixed(1)}%
              </div>
              <div className="qx-small">Unweighted first to latest</div>
            </div>
            <div className="qx-panel qx-summary-item">
              <div className="qx-sub">Products costing more</div>
              <div className="value">
                {items.filter((i) => i.pct_change > 0).length}
              </div>
              <div className="qx-small">Based on observed unit prices</div>
            </div>
          </div>
          <section className="qx-panel">
            <header className="qx-panel-section flex items-center justify-between flex-wrap gap-3">
              <div>
                <h2>Tracked products</h2>
                <p className="qx-sub mt-1">
                  Open a product for purchase history.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <div className="qx-search w-48">
                  <Search size={15} />
                  <input
                    aria-label="Search products"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search products"
                  />
                </div>
                <div className="qx-segments">
                  {(
                    [
                      ["all", "All"],
                      ["up", "Rising"],
                      ["down", "Flat / falling"],
                    ] as const
                  ).map(([key, label]) => (
                    <button
                      className={direction === key ? "active" : ""}
                      key={key}
                      onClick={() => setDirection(key)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <select
                  className="qx-select"
                  aria-label="Sort products"
                  value={sort}
                  onChange={(e) => setSort(e.target.value as typeof sort)}
                >
                  <option value="change">Price change</option>
                  <option value="name">Name</option>
                </select>
              </div>
            </header>
            <div className="qx-table-wrap">
              <table className="qx-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th className="right">Purchases</th>
                    <th className="right">First price</th>
                    <th className="right">Latest price</th>
                    <th className="right">Change</th>
                    <th>Lowest observed</th>
                    <th aria-label="Details" />
                  </tr>
                </thead>
                <tbody>
                  {matching.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="text-center !p-8">
                        No matching products.
                      </td>
                    </tr>
                  ) : (
                    matching.map((i) => {
                      const isOpen = expanded === i.canonical_name;
                      const unit =
                        i.comparable_unit && i.comparable_unit !== "unit"
                          ? i.comparable_unit
                          : "item";
                      const chart = i.history.map((h) => ({
                        ...h,
                        label: formatShortDate(h.date),
                      }));
                      return (
                        <Fragment key={i.canonical_name}>
                          <tr
                            className="interactive"
                            onClick={() =>
                              setExpanded(isOpen ? null : i.canonical_name)
                            }
                          >
                            <td>
                              <button
                                className="font-semibold capitalize text-left"
                                aria-expanded={isOpen}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setExpanded(isOpen ? null : i.canonical_name);
                                }}
                              >
                                {i.canonical_name}
                              </button>
                              <p className="qx-small mt-1">per {unit}</p>
                            </td>
                            <td className="right">{i.purchase_count}</td>
                            <td className="right">
                              {formatINR(i.first_unit_price)}
                            </td>
                            <td className="right font-semibold">
                              {formatINR(i.latest_unit_price)}
                            </td>
                            <td className="right">
                              <span
                                className={
                                  "qx-chip " + (i.pct_change > 0 ? "warn" : "")
                                }
                              >
                                {i.pct_change > 0 ? "+" : ""}
                                {i.pct_change.toFixed(1)}%
                              </span>
                            </td>
                            <td>
                              <PlatformBadge platform={i.cheapest_platform} />
                            </td>
                            <td>
                              {isOpen ? (
                                <ChevronDown size={16} />
                              ) : (
                                <ChevronRight size={16} />
                              )}
                            </td>
                          </tr>
                          {isOpen && (
                            <tr className="expanded">
                              <td colSpan={7}>
                                <div className="qx-detail">
                                  <div className="qx-detail-block">
                                    <h2>Price per {unit}</h2>
                                    <div className="qx-chart-short mt-4">
                                      <ResponsiveContainer
                                        width="100%"
                                        height="100%"
                                      >
                                        <LineChart
                                          data={chart}
                                          margin={{
                                            left: -15,
                                            right: 15,
                                            top: 10,
                                            bottom: 0,
                                          }}
                                        >
                                          <CartesianGrid
                                            stroke="#dedfd5"
                                            strokeDasharray="3 4"
                                            vertical={false}
                                          />
                                          <XAxis
                                            dataKey="label"
                                            tick={{
                                              fontSize: 10,
                                              fill: "#68736a",
                                            }}
                                            axisLine={false}
                                            tickLine={false}
                                          />
                                          <YAxis
                                            domain={["auto", "auto"]}
                                            tick={{
                                              fontSize: 11,
                                              fill: "#68736a",
                                            }}
                                            axisLine={false}
                                            tickLine={false}
                                          />
                                          <Tooltip
                                            contentStyle={chartTooltip}
                                            formatter={(v) =>
                                              formatINR(Number(v))
                                            }
                                          />
                                          <Line
                                            type="linear"
                                            dataKey="unit_price"
                                            name={"Price per " + unit}
                                            stroke="#47725e"
                                            strokeWidth={2.5}
                                            dot={{
                                              r: 4,
                                              fill: "#47725e",
                                              stroke: "#fff",
                                            }}
                                          />
                                        </LineChart>
                                      </ResponsiveContainer>
                                    </div>
                                  </div>
                                  <div className="qx-detail-block">
                                    <h2>Purchases</h2>
                                    {i.history.map((h, index) => (
                                      <div
                                        className="qx-detail-row"
                                        key={index}
                                      >
                                        <div>
                                          <PlatformBadge
                                            platform={h.platform}
                                          />
                                          <p className="qx-small mt-1">
                                            {formatShortDate(h.date)}
                                          </p>
                                        </div>
                                        <b>
                                          {formatINR(h.unit_price)}/{unit}
                                        </b>
                                      </div>
                                    ))}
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
          <p className="qx-small mt-4">
            Lowest observed means the cheapest normalized price recorded in your
            receipts, not the current app price.
          </p>
        </>
      )}
    </>
  );
}
