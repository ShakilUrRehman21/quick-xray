"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  CopyX,
  FileUp,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { PlatformBadge } from "@/components/PlatformBadge";
import {
  fetchOrders,
  fetchOverviewStats,
  uploadInvoice,
  type UploadOutcome,
} from "@/lib/api";
import { formatINR, formatShortDate } from "@/lib/format";
import type { OverviewStats, ParsedOrder } from "@/lib/types";

interface UploadQueueItem {
  id: string;
  filename: string;
  state: "uploading" | "parsed" | "duplicate" | "review" | "error";
  detail: string;
}

export default function OverviewPage() {
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [orders, setOrders] = useState<ParsedOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadQueue, setUploadQueue] = useState<UploadQueueItem[]>([]);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [overviewData, ordersData] = await Promise.all([
        fetchOverviewStats(),
        fetchOrders(),
      ]);
      setStats(overviewData);
      setOrders(ordersData);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to backend API."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList).filter(
      (f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf")
    );
    if (files.length === 0) return;

    const initialItems: UploadQueueItem[] = files.map((file, idx) => ({
      id: `${Date.now()}-${idx}-${file.name}`,
      filename: file.name,
      state: "uploading",
      detail: "Extracting text and validating totals",
    }));

    setUploadQueue((prev) => [...initialItems, ...prev].slice(0, 12));

    for (let i = 0; i < files.length; i += 1) {
      const file = files[i];
      const itemId = initialItems[i].id;
      const outcome: UploadOutcome = await uploadInvoice(file);

      setUploadQueue((prev) =>
        prev.map((row) => {
          if (row.id !== itemId) return row;
          if (outcome.status === "parsed") {
            return {
              ...row,
              state: "parsed",
              detail: `Parsed ${outcome.data.order.order_id} (${formatINR(
                outcome.data.order.grand_total
              )})`,
            };
          }
          if (outcome.status === "review") {
            return {
              ...row,
              state: "review",
              detail: `Flagged for review (delta ${formatINR(outcome.data.delta)})`,
            };
          }
          if (outcome.status === "duplicate") {
            return {
              ...row,
              state: "duplicate",
              detail: "Duplicate skipped",
            };
          }
          return {
            ...row,
            state: "error",
            detail: outcome.message,
          };
        })
      );
    }

    await loadDashboard();
    window.dispatchEvent(new Event("quickxray:refresh"));
  };

  const avgFeePerOrder =
    stats && stats.total_orders > 0
      ? stats.total_hidden_fees / stats.total_orders
      : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-zinc-200 pb-4">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
            Ledger Overview
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-zinc-950">
            Invoice Ingestion &amp; Spend Summary
          </h1>
        </div>
        <button
          type="button"
          onClick={() => void loadDashboard()}
          className="inline-flex items-center gap-2 border border-zinc-300 bg-white px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-zinc-800 hover:border-zinc-950 hover:text-zinc-950"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">
          <span className="font-mono text-xs font-semibold uppercase tracking-wider">
            API Error:
          </span>{" "}
          {error}
        </div>
      )}

      {/* Multi-file PDF Drag-and-Drop Zone */}
      <section className="border border-zinc-200 bg-white">
        <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-2.5">
          <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-zinc-600">
            Batch PDF Upload
          </span>
          <span className="font-mono text-[11px] text-zinc-500">
            Blinkit / Zepto / Swiggy Instamart
          </span>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            void handleFiles(e.dataTransfer.files);
          }}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              fileInputRef.current?.click();
            }
          }}
          className={`flex cursor-pointer flex-col items-center justify-center border-2 border-dashed m-4 px-6 py-8 text-center transition-colors ${
            isDragging
              ? "border-zinc-950 bg-zinc-100"
              : "border-zinc-300 bg-zinc-50/50 hover:border-zinc-500"
          }`}
        >
          <FileUp className="h-6 w-6 text-zinc-700" strokeWidth={1.5} />
          <p className="mt-2.5 text-sm font-medium text-zinc-900">
            Drop one or more invoice PDFs here, or click to select files
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-500">
            SHA-256 deduplication enabled; arithmetic mismatches route to Review Queue
          </p>
          <input
            ref={fileInputRef}
            type="file"
            accept="application/pdf,.pdf"
            multiple
            className="hidden"
            onChange={(e) => {
              void handleFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </div>

        {uploadQueue.length > 0 && (
          <div className="border-t border-zinc-200 divide-y divide-zinc-200">
            {uploadQueue.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
              >
                <span className="font-mono font-medium text-zinc-900">
                  {item.filename}
                </span>
                <span className="inline-flex items-center gap-1.5 font-mono">
                  {item.state === "uploading" && (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-zinc-600" />
                      <span className="text-zinc-600">{item.detail}</span>
                    </>
                  )}
                  {item.state === "parsed" && (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" />
                      <span className="text-emerald-700">{item.detail}</span>
                    </>
                  )}
                  {item.state === "duplicate" && (
                    <>
                      <CopyX className="h-3.5 w-3.5 text-amber-700" />
                      <span className="text-amber-700">{item.detail}</span>
                    </>
                  )}
                  {item.state === "review" && (
                    <>
                      <AlertTriangle className="h-3.5 w-3.5 text-red-700" />
                      <span className="text-red-700">{item.detail}</span>
                    </>
                  )}
                  {item.state === "error" && (
                    <>
                      <AlertTriangle className="h-3.5 w-3.5 text-red-700" />
                      <span className="text-red-700">{item.detail}</span>
                    </>
                  )}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 4 KPI Cards */}
      <section className="grid grid-cols-1 gap-px border border-zinc-200 bg-zinc-200 sm:grid-cols-2 lg:grid-cols-4">
        <div className="bg-white p-5">
          <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
            Total Spend
          </p>
          <p className="mt-2 font-mono text-2xl font-semibold tracking-tight text-zinc-950 tabular-nums">
            {loading || !stats ? "--" : formatINR(stats.total_spend)}
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            Gross grand total across all invoices
          </p>
        </div>

        <div className="bg-white p-5">
          <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
            Total Hidden Fees
          </p>
          <div className="mt-2 flex items-baseline gap-2.5">
            <p className="font-mono text-2xl font-semibold tracking-tight text-red-700 tabular-nums">
              {loading || !stats ? "--" : formatINR(stats.total_hidden_fees)}
            </p>
            {stats && (
              <span className="border border-red-200 bg-red-50 px-1.5 py-0.5 font-mono text-xs font-medium text-red-700 tabular-nums">
                {stats.hidden_fee_pct.toFixed(2)}% of spend
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-zinc-500">
            Handling + Delivery + Surge fees
          </p>
        </div>

        <div className="bg-white p-5">
          <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
            Orders Analyzed
          </p>
          <p className="mt-2 font-mono text-2xl font-semibold tracking-tight text-zinc-950 tabular-nums">
            {loading || !stats ? "--" : stats.total_orders}
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            {stats ? `${stats.needs_review_count} flagged for review` : "DuckDB ledger"}
          </p>
        </div>

        <div className="bg-white p-5">
          <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
            Avg Fee per Order
          </p>
          <p className="mt-2 font-mono text-2xl font-semibold tracking-tight text-zinc-950 tabular-nums">
            {loading || !stats ? "--" : formatINR(avgFeePerOrder)}
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            Mean surcharge burden per order
          </p>
        </div>
      </section>

      {/* Recent Orders Table */}
      <section className="border border-zinc-200 bg-white">
        <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-3">
          <h2 className="font-mono text-xs font-semibold uppercase tracking-widest text-zinc-700">
            Recent Orders ({orders.length})
          </h2>
          {stats && stats.needs_review_count > 0 && (
            <Link
              href="/review"
              className="border border-red-300 bg-red-50 px-2.5 py-1 font-mono text-[11px] uppercase tracking-wider text-red-700 hover:bg-red-100"
            >
              Open Review Queue ({stats.needs_review_count})
            </Link>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-zinc-200 bg-zinc-50 font-mono text-[11px] uppercase tracking-wider text-zinc-500">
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
            <tbody className="divide-y divide-zinc-200">
              {!loading && orders.length === 0 ? (
                <tr>
                  <td
                    colSpan={8}
                    className="px-4 py-10 text-center font-mono text-xs text-zinc-500"
                  >
                    No invoices uploaded yet. Drop PDF files above to populate the ledger.
                  </td>
                </tr>
              ) : (
                orders.map((order) => {
                  const hiddenFees =
                    order.handling_fee + order.delivery_fee + order.surge_fee;
                  return (
                    <tr key={order.order_id} className="hover:bg-zinc-50">
                      <td className="px-4 py-2.5 font-mono text-xs font-medium text-zinc-950">
                        {order.order_id}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-xs text-zinc-600 tabular-nums">
                        {formatShortDate(order.order_date)}
                      </td>
                      <td className="px-4 py-2.5">
                        <PlatformBadge platform={order.platform} />
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs text-zinc-700 tabular-nums">
                        {order.line_items.length}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs text-zinc-700 tabular-nums">
                        {formatINR(order.subtotal)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs text-red-700 tabular-nums">
                        {formatINR(hiddenFees)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs font-semibold text-zinc-950 tabular-nums">
                        {formatINR(order.grand_total)}
                      </td>
                      <td className="px-4 py-2.5">
                        {order.needs_review ? (
                          <Link
                            href="/review"
                            className="inline-flex items-center border border-red-300 bg-red-50 px-2 py-0.5 font-mono text-[11px] uppercase tracking-wider text-red-700 hover:bg-red-100"
                          >
                            Needs Review
                          </Link>
                        ) : (
                          <span className="inline-flex items-center border border-emerald-300 bg-emerald-50 px-2 py-0.5 font-mono text-[11px] uppercase tracking-wider text-emerald-700">
                            Verified
                          </span>
                        )}
                      </td>
                    </tr>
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
