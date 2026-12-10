"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, CheckCircle2 } from "lucide-react";
import { PlatformBadge } from "@/components/PlatformBadge";
import { fetchOrders, updateOrderReview } from "@/lib/api";
import { formatINR, formatShortDate } from "@/lib/format";
import type { ParsedOrder } from "@/lib/types";

interface DraftOrderFields {
  subtotal: string;
  handling_fee: string;
  delivery_fee: string;
  surge_fee: string;
  tax: string;
  discount: string;
  grand_total: string;
}

function toDraft(order: ParsedOrder): DraftOrderFields {
  return {
    subtotal: String(order.subtotal),
    handling_fee: String(order.handling_fee),
    delivery_fee: String(order.delivery_fee),
    surge_fee: String(order.surge_fee),
    tax: String(order.tax),
    discount: String(order.discount),
    grand_total: String(order.grand_total),
  };
}

export default function ReviewQueuePage() {
  const [orders, setOrders] = useState<ParsedOrder[]>([]);
  const [drafts, setDrafts] = useState<Record<string, DraftOrderFields>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const flagged = await fetchOrders(true);
      setOrders(flagged);
      const nextDrafts: Record<string, DraftOrderFields> = {};
      for (const order of flagged) {
        nextDrafts[order.order_id] = toDraft(order);
      }
      setDrafts(nextDrafts);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load review queue."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  const handleFieldChange = (
    orderId: string,
    field: keyof DraftOrderFields,
    value: string
  ) => {
    setDrafts((prev) => ({
      ...prev,
      [orderId]: {
        ...prev[orderId],
        [field]: value,
      },
    }));
  };

  const handleSave = async (orderId: string) => {
    const draft = drafts[orderId];
    if (!draft) return;

    setSavingId(orderId);
    setError(null);
    try {
      await updateOrderReview(orderId, {
        needs_review: false,
        subtotal: Number(draft.subtotal) || 0,
        handling_fee: Number(draft.handling_fee) || 0,
        delivery_fee: Number(draft.delivery_fee) || 0,
        surge_fee: Number(draft.surge_fee) || 0,
        tax: Number(draft.tax) || 0,
        discount: Number(draft.discount) || 0,
        grand_total: Number(draft.grand_total) || 0,
      });
      await loadQueue();
      window.dispatchEvent(new Event("quickxray:refresh"));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : `Failed to save ${orderId}.`
      );
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-zinc-200 pb-4">
        <p className="font-mono text-[11px] uppercase tracking-widest text-zinc-500">
          Arithmetic Reconciliation
        </p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-zinc-950">
          Review Queue
        </h1>
      </div>

      {error && (
        <div className="border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="border border-zinc-200 bg-white px-4 py-12 text-center font-mono text-xs text-zinc-500">
          Loading flagged orders...
        </div>
      ) : orders.length === 0 ? (
        <div className="flex flex-col items-center justify-center border border-zinc-200 bg-white px-6 py-14 text-center">
          <CheckCircle2 className="h-6 w-6 text-emerald-700" strokeWidth={1.5} />
          <p className="mt-3 font-mono text-sm font-medium text-zinc-950">
            Review Queue Empty
          </p>
          <p className="mt-1 text-xs text-zinc-500">
            All uploaded invoices pass arithmetic validation within tolerance.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => {
            const draft = drafts[order.order_id] ?? toDraft(order);
            const itemsSum = order.line_items.reduce(
              (acc, item) => acc + item.total_price,
              0
            );
            const computed =
              itemsSum +
              (Number(draft.handling_fee) || 0) +
              (Number(draft.delivery_fee) || 0) +
              (Number(draft.surge_fee) || 0) +
              (Number(draft.tax) || 0) -
              (Number(draft.discount) || 0);
            const delta = computed - (Number(draft.grand_total) || 0);
            const balanced = Math.abs(delta) <= 1.0;

            return (
              <section
                key={order.order_id}
                className="border border-zinc-200 bg-white"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-200 bg-zinc-50 px-4 py-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="font-mono text-sm font-semibold text-zinc-950">
                      {order.order_id}
                    </span>
                    <PlatformBadge platform={order.platform} />
                    <span className="font-mono text-xs text-zinc-600 tabular-nums">
                      {formatShortDate(order.order_date)}
                    </span>
                    <span className="font-mono text-xs text-zinc-500 tabular-nums">
                      Items Sum: {formatINR(itemsSum)} ({order.line_items.length}{" "}
                      items)
                    </span>
                  </div>

                  <div className="flex items-center gap-3">
                    <span
                      className={`border px-2 py-0.5 font-mono text-xs tabular-nums ${
                        balanced
                          ? "border-emerald-300 bg-emerald-50 text-emerald-700"
                          : "border-red-300 bg-red-50 text-red-700"
                      }`}
                    >
                      Delta: {delta >= 0 ? "+" : ""}
                      {formatINR(delta)}
                    </span>
                    <button
                      type="button"
                      disabled={savingId === order.order_id}
                      onClick={() => void handleSave(order.order_id)}
                      className="inline-flex items-center gap-1.5 border border-zinc-950 bg-zinc-950 px-3 py-1.5 font-mono text-xs uppercase tracking-wider text-white hover:bg-zinc-800 disabled:opacity-50"
                    >
                      <Check className="h-3.5 w-3.5" />
                      {savingId === order.order_id ? "Saving..." : "Save"}
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 p-4 sm:grid-cols-4 lg:grid-cols-7">
                  {(
                    [
                      ["subtotal", "Subtotal"],
                      ["handling_fee", "Handling Fee"],
                      ["delivery_fee", "Delivery Fee"],
                      ["surge_fee", "Surge Fee"],
                      ["tax", "Tax"],
                      ["discount", "Discount"],
                      ["grand_total", "Grand Total"],
                    ] as const
                  ).map(([field, label]) => (
                    <label key={field} className="block">
                      <span className="block font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                        {label}
                      </span>
                      <input
                        type="number"
                        step="0.01"
                        value={draft[field]}
                        onChange={(e) =>
                          handleFieldChange(order.order_id, field, e.target.value)
                        }
                        className="mt-1 w-full border border-zinc-300 bg-white px-2.5 py-1.5 font-mono text-xs text-zinc-950 tabular-nums focus:border-zinc-950 focus:outline-none"
                      />
                    </label>
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
