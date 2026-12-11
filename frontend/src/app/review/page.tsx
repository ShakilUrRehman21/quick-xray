"use client";

import { useMemo, useState } from "react";
import { Calculator, Check, CheckCircle2 } from "lucide-react";
import { useLedger } from "@/components/LedgerContext";
import { PerspectiveCard } from "@/components/PerspectiveCard";
import { PlatformBadge } from "@/components/PlatformBadge";
import { updateOrderReview } from "@/lib/api";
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
  const { orders: allOrders, loading, refresh } = useLedger();
  const [drafts, setDrafts] = useState<Record<string, DraftOrderFields>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const orders = useMemo(
    () => allOrders.filter((order) => order.needs_review),
    [allOrders]
  );

  const totalDiscrepancy = useMemo(() => {
    return orders.reduce((acc, order) => {
      const draft = drafts[order.order_id] ?? toDraft(order);
      const itemsSum = order.line_items.reduce(
        (sum, item) => sum + item.total_price,
        0
      );
      const computed =
        itemsSum +
        (Number(draft.handling_fee) || 0) +
        (Number(draft.delivery_fee) || 0) +
        (Number(draft.surge_fee) || 0) +
        (Number(draft.tax) || 0) -
        (Number(draft.discount) || 0);
      return acc + Math.abs(computed - (Number(draft.grand_total) || 0));
    }, 0);
  }, [orders, drafts]);

  const handleFieldChange = (
    order: ParsedOrder,
    field: keyof DraftOrderFields,
    value: string
  ) => {
    setDrafts((prev) => ({
      ...prev,
      [order.order_id]: {
        ...(prev[order.order_id] ?? toDraft(order)),
        [field]: value,
      },
    }));
  };

  const handleAutoBalance = (order: ParsedOrder) => {
    const draft = drafts[order.order_id] ?? toDraft(order);
    const itemsSum = order.line_items.reduce(
      (acc, item) => acc + item.total_price,
      0
    );
    const computedGrandTotal =
      itemsSum +
      (Number(draft.handling_fee) || 0) +
      (Number(draft.delivery_fee) || 0) +
      (Number(draft.surge_fee) || 0) +
      (Number(draft.tax) || 0) -
      (Number(draft.discount) || 0);

    setDrafts((prev) => ({
      ...prev,
      [order.order_id]: {
        ...draft,
        subtotal: itemsSum.toFixed(2),
        grand_total: computedGrandTotal.toFixed(2),
      },
    }));
  };

  const handleSave = async (order: ParsedOrder) => {
    const draft = drafts[order.order_id] ?? toDraft(order);
    setSavingId(order.order_id);
    setSaveError(null);
    try {
      await updateOrderReview(order.order_id, {
        needs_review: false,
        subtotal: Number(draft.subtotal) || 0,
        handling_fee: Number(draft.handling_fee) || 0,
        delivery_fee: Number(draft.delivery_fee) || 0,
        surge_fee: Number(draft.surge_fee) || 0,
        tax: Number(draft.tax) || 0,
        discount: Number(draft.discount) || 0,
        grand_total: Number(draft.grand_total) || 0,
      });
      await refresh();
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : `Failed to save ${order.order_id}.`
      );
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#e4ddd0] pb-4">
        <p className="font-mono text-[11px] uppercase tracking-widest text-[#C2410C]">
          Arithmetic Reconciliation
        </p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-[#181615] sm:text-3xl">
          Review Queue
        </h1>
      </div>

      {saveError && (
        <div className="border border-[#C2410C]/40 bg-[#C2410C]/10 px-4 py-3 text-sm text-[#C2410C]">
          {saveError}
        </div>
      )}

      {/* Queue Summary Strip */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <PerspectiveCard spotlightColor="rgba(180, 83, 9, 0.08)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
              Pending Review
            </p>
            <p className="mt-1.5 font-mono text-2xl font-semibold text-[#181615] tabular-nums">
              {orders.length}
            </p>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(194, 65, 12, 0.09)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
              Combined Discrepancy
            </p>
            <p className="mt-1.5 font-mono text-2xl font-semibold text-[#C2410C] tabular-nums">
              {formatINR(totalDiscrepancy)}
            </p>
          </div>
        </PerspectiveCard>

        <PerspectiveCard spotlightColor="rgba(4, 120, 87, 0.08)">
          <div className="p-4">
            <p className="font-mono text-[11px] uppercase tracking-widest text-[#78716c]">
              Validation Threshold
            </p>
            <p className="mt-1.5 font-mono text-2xl font-semibold text-[#181615] tabular-nums">
              ±₹1.00
            </p>
          </div>
        </PerspectiveCard>
      </section>

      {loading ? (
        <div className="border border-[#e4ddd0] bg-white px-4 py-12 text-center font-mono text-xs text-[#78716c]">
          Loading flagged orders...
        </div>
      ) : orders.length === 0 ? (
        <div className="flex flex-col items-center justify-center border border-[#e4ddd0] bg-white px-6 py-16 text-center">
          <CheckCircle2 className="h-6 w-6 text-[#047857]" strokeWidth={1.5} />
          <p className="mt-3 font-mono text-sm font-medium text-[#181615]">
            Review Queue Empty
          </p>
          <p className="mt-1 text-xs text-[#78716c]">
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
                className="border border-[#e4ddd0] bg-white"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#e4ddd0] bg-[#f2ede4] px-4 py-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="font-mono text-sm font-semibold text-[#181615]">
                      {order.order_id}
                    </span>
                    <PlatformBadge platform={order.platform} />
                    <span className="font-mono text-xs text-[#78716c] tabular-nums">
                      {formatShortDate(order.order_date)}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`border px-2 py-1 font-mono text-xs tabular-nums ${
                        balanced
                          ? "border-[#047857]/35 bg-[#047857]/10 text-[#047857]"
                          : "border-[#C2410C]/40 bg-[#C2410C]/10 text-[#C2410C]"
                      }`}
                    >
                      Delta: {delta >= 0 ? "+" : ""}
                      {formatINR(delta)}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleAutoBalance(order)}
                      className="inline-flex items-center gap-1.5 border border-[#e4ddd0] bg-white px-2.5 py-1.5 font-mono text-xs uppercase tracking-wider text-[#181615] hover:border-[#181615]"
                    >
                      <Calculator className="h-3.5 w-3.5 text-[#047857]" />
                      Auto-Balance
                    </button>
                    <button
                      type="button"
                      disabled={savingId === order.order_id}
                      onClick={() => void handleSave(order)}
                      className="inline-flex items-center gap-1.5 border border-[#047857] bg-[#047857] px-3 py-1.5 font-mono text-xs font-semibold uppercase tracking-wider text-white hover:bg-[#065f46] disabled:opacity-50"
                    >
                      <Check className="h-3.5 w-3.5" />
                      {savingId === order.order_id ? "Saving..." : "Save & Verify"}
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-12">
                  {/* Left: Line items context */}
                  <div className="border-b border-[#e4ddd0] bg-[#faf8f4] p-4 lg:col-span-5 lg:border-b-0 lg:border-r">
                    <div className="flex items-center justify-between pb-2">
                      <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-[#78716c]">
                        Parsed Line Items ({order.line_items.length})
                      </span>
                      <span className="font-mono text-xs font-semibold text-[#181615] tabular-nums">
                        Sum: {formatINR(itemsSum)}
                      </span>
                    </div>
                    <div className="divide-y divide-[#e4ddd0] border border-[#e4ddd0] bg-white">
                      {order.line_items.map((item, idx) => (
                        <div
                          key={`${order.order_id}-rev-item-${idx}`}
                          className="flex items-center justify-between px-3 py-2 text-xs"
                        >
                          <span className="truncate pr-2 text-[#181615]">
                            {item.raw_name}
                          </span>
                          <span className="shrink-0 font-mono text-[#78716c] tabular-nums">
                            {item.quantity} x {formatINR(item.unit_price)} ={" "}
                            <span className="font-semibold text-[#181615]">
                              {formatINR(item.total_price)}
                            </span>
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Right: Editable equation fields */}
                  <div className="p-4 lg:col-span-7">
                    <div className="mb-3 flex items-center justify-between font-mono text-[11px] text-[#78716c]">
                      <span className="uppercase tracking-widest">
                        Ledger Fields
                      </span>
                      <span className="tabular-nums">
                        Computed Total:{" "}
                        <span className="font-semibold text-[#181615]">
                          {formatINR(computed)}
                        </span>
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                      {(
                        [
                          ["subtotal", "Subtotal"],
                          ["handling_fee", "Handling Fee"],
                          ["delivery_fee", "Delivery Fee"],
                          ["surge_fee", "Surge Fee"],
                          ["tax", "Tax / GST"],
                          ["discount", "Discount"],
                          ["grand_total", "Grand Total"],
                        ] as const
                      ).map(([field, label]) => (
                        <label key={field} className="block">
                          <span className="block font-mono text-[10px] uppercase tracking-wider text-[#78716c]">
                            {label}
                          </span>
                          <input
                            type="number"
                            step="0.01"
                            value={draft[field]}
                            onChange={(e) =>
                              handleFieldChange(order, field, e.target.value)
                            }
                            className="mt-1 w-full border border-[#e4ddd0] bg-[#faf8f4] px-2.5 py-1.5 font-mono text-xs text-[#181615] tabular-nums focus:border-[#047857] focus:outline-none"
                          />
                        </label>
                      ))}
                    </div>
                  </div>
                </div>
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
