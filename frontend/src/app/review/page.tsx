"use client";

import { useState } from "react";
import { AlertCircle, Check, CheckCircle2, Plus, Trash2 } from "lucide-react";
import { useLedger } from "@/components/LedgerContext";
import { usePagedOrders } from "@/lib/usePagedOrders";
import { Pagination } from "@/components/Pagination";
import { PlatformBadge } from "@/components/PlatformBadge";
import {
  EmptyState,
  Loading,
  Notice,
  PageHeader,
  receiptLabel,
  receiptDateLabel,
  extractionLabel,
} from "@/components/Design";
import { deleteOrder, updateOrderReview } from "@/lib/api";
import { formatINR } from "@/lib/format";
import type { ParsedOrder } from "@/lib/types";

const fields = [
  ["subtotal", "Items subtotal"],
  ["handling_fee", "Handling / packaging / platform fee"],
  ["delivery_fee", "Delivery fee"],
  ["surge_fee", "Surge fee"],
  ["tax", "Tax / GST"],
  ["discount", "Discount"],
  ["grand_total", "Printed grand total"],
] as const;
type AmountField = (typeof fields)[number][0];
type DraftItem = {
  raw_name: string;
  quantity: string;
  total_price: string;
  suggestionIndex?: number;
};
const valid = (v: string) =>
  v.trim() !== "" && Number.isFinite(Number(v)) && Number(v) >= 0;

function ReviewEditor({
  order,
  onDone,
  onDirty,
}: {
  order: ParsedOrder;
  onDone: () => Promise<void>;
  onDirty: () => void;
}) {
  const reasons = order.review_reasons ?? [];
  const [receiptNumber, setReceiptNumber] = useState(
    reasons.includes("Receipt number not found") ||
      (!order.receipt_number && order.order_id.includes("-REVIEW-"))
      ? ""
      : receiptLabel(order),
  );
  const missingDate =
    !!order.receipt_month_day || reasons.includes("Receipt date not found");
  const [fullDate, setFullDate] = useState(
    missingDate ? "" : order.order_date.slice(0, 10),
  );
  const [year, setYear] = useState("");
  const [yearOnly, setYearOnly] = useState(!!order.receipt_month_day);
  const candidate = year + "-" + order.receipt_month_day;
  const validYear =
    /^(19|20)\d{2}$/.test(year) &&
    new Date(candidate + "T00:00:00Z").toISOString().startsWith(candidate);
  const date = yearOnly ? (validYear ? candidate : "") : fullDate;
  const [items, setItems] = useState<DraftItem[]>(
    order.line_items.map((i) => ({
      raw_name: i.raw_name,
      quantity: String(i.quantity),
      total_price: String(i.total_price),
    })),
  );
  const suggestions = (order.item_suggestions ?? [])
    .map((item, index) => ({ ...item, index }))
    .filter((item) => !items.some((row) => row.suggestionIndex === item.index));
  const [amounts, setAmounts] = useState<Record<AmountField, string>>(
    () =>
      Object.fromEntries(fields.map(([k]) => [k, String(order[k])])) as Record<
        AmountField,
        string
      >,
  );
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const itemSum = items.reduce((a, i) => a + (Number(i.total_price) || 0), 0);
  const computed =
    itemSum +
    Number(amounts.handling_fee) +
    Number(amounts.delivery_fee) +
    Number(amounts.surge_fee) +
    Number(amounts.tax) -
    Number(amounts.discount);
  const delta = computed - Number(amounts.grand_total);
  const hasItems = items.length > 0;
  const reconciled =
    hasItems &&
    Math.abs(delta) <= 1 &&
    Math.abs(itemSum - Number(amounts.subtotal)) <= 1;
  const validDraft =
    receiptNumber.trim().length > 0 &&
    !!date &&
    Object.values(amounts).every(valid) &&
    items.length > 0 &&
    items.every(
      (i) =>
        i.raw_name.trim() &&
        valid(i.quantity) &&
        Number(i.quantity) > 0 &&
        valid(i.total_price),
    );
  function touch() {
    onDirty();
    setChecked(false);
  }
  async function save() {
    if (!checked || !reconciled || !validDraft) return;
    setBusy(true);
    setError(null);
    try {
      await updateOrderReview(order.order_id, {
        needs_review: false,
        receipt_number: receiptNumber.trim(),
        order_date:
          date !== order.order_date.slice(0, 10) || missingDate
            ? new Date(date + "T00:00:00Z").toISOString()
            : undefined,
        ...Object.fromEntries(
          fields.map(([field]) => [field, Number(amounts[field])]),
        ),
        line_items: items.map((i) => ({
          raw_name: i.raw_name.trim(),
          quantity: Number(i.quantity),
          total_price: Number(i.total_price),
        })),
      });
      await onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify receipt");
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    if (!window.confirm("Permanently delete this receipt?")) return;
    setBusy(true);
    setError(null);
    try {
      await deleteOrder(order.order_id);
      await onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete receipt");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="qx-panel">
      <div className="qx-panel-section border-b border-[#dedfd5]">
        <div className="flex flex-wrap justify-between gap-3 items-center">
          <PlatformBadge platform={order.platform} />
          <span className="qx-small">{extractionLabel(order)}</span>
          <span className="qx-chip warn">
            <AlertCircle size={13} /> Pending verification
          </span>
        </div>
        <h2 className="!text-xl mt-4">Check receipt details</h2>
        <p className="qx-sub mt-2">
          Compare these fields with your original receipt before verifying. The
          original file is not stored.
        </p>
        {reasons.length > 0 && (
          <div className="bg-[#f8e9df] rounded-lg p-3 mt-4">
            <p className="text-sm font-semibold text-[#943b2a]">
              Why this needs review
            </p>
            <ul className="mt-2 space-y-1 text-xs text-[#943b2a]">
              {reasons.map((r) => (
                <li key={r}>• {r}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="grid sm:grid-cols-2 gap-3 mt-5">
          <label className="qx-field">
            Receipt number
            <input
              className="qx-input"
              value={receiptNumber}
              placeholder="From the original receipt"
              onChange={(e) => {
                setReceiptNumber(e.target.value);
                touch();
              }}
            />
          </label>
          {yearOnly ? (
            <div className="qx-field">
              <label htmlFor="receipt-year">Receipt date</label>
              <div className="flex items-center gap-3">
                <span className="whitespace-nowrap">
                  {receiptDateLabel(order)}
                </span>
                <input
                  id="receipt-year"
                  aria-label="Receipt year"
                  className="qx-input max-w-28"
                  inputMode="numeric"
                  placeholder="YYYY"
                  maxLength={4}
                  value={year}
                  onChange={(e) => {
                    setYear(e.target.value.replace(/\D/g, ""));
                    touch();
                  }}
                />
                <button
                  type="button"
                  className="underline"
                  onClick={() => {
                    setFullDate(date);
                    setYearOnly(false);
                    touch();
                  }}
                >
                  Edit full date
                </button>
              </div>
              {year.length === 4 && !validYear && (
                <span role="alert">Check the year and date.</span>
              )}
            </div>
          ) : (
            <label className="qx-field">
              Receipt date
              <input
                className="qx-input"
                type="date"
                value={date}
                onChange={(e) => {
                  setFullDate(e.target.value);
                  touch();
                }}
              />
            </label>
          )}
        </div>
      </div>
      <div className="qx-panel-section border-b border-[#dedfd5]">
        <div className="qx-panel-head">
          <div>
            <h2>Line items</h2>
            <p className="qx-sub mt-1">
              Correct names, quantities and line totals.
            </p>
          </div>
          <span className="qx-number">{formatINR(itemSum)}</span>
        </div>
        <div className="qx-editor-item qx-small mb-2">
          <span>Product</span>
          <span>Qty</span>
          <span>Line total</span>
          <span />
        </div>
        <div className="grid gap-2">
          {items.map((item, index) => (
            <div className="qx-editor-item" key={index}>
              <input
                aria-label={"Product " + (index + 1)}
                className="qx-input"
                value={item.raw_name}
                placeholder="Product name"
                onChange={(e) => {
                  setItems((a) =>
                    a.map((i, k) =>
                      k === index ? { ...i, raw_name: e.target.value } : i,
                    ),
                  );
                  touch();
                }}
              />
              <input
                aria-label={"Quantity " + (index + 1)}
                className="qx-input"
                value={item.quantity}
                type="number"
                min={0}
                step="any"
                onChange={(e) => {
                  setItems((a) =>
                    a.map((i, k) =>
                      k === index ? { ...i, quantity: e.target.value } : i,
                    ),
                  );
                  touch();
                }}
              />
              <input
                aria-label={"Line total " + (index + 1)}
                className="qx-input"
                value={item.total_price}
                type="number"
                min={0}
                step="0.01"
                onChange={(e) => {
                  setItems((a) =>
                    a.map((i, k) =>
                      k === index ? { ...i, total_price: e.target.value } : i,
                    ),
                  );
                  touch();
                }}
              />
              <button
                aria-label={"Remove product " + (index + 1)}
                className="qx-btn quiet !p-1"
                onClick={() => {
                  setItems((a) => a.filter((_, k) => k !== index));
                  touch();
                }}
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))}
        </div>
        <button
          className="qx-btn mt-3"
          onClick={() => {
            setItems((a) => [
              ...a,
              { raw_name: "", quantity: "1", total_price: "" },
            ]);
            touch();
          }}
        >
          <Plus size={14} /> Add line item
        </button>
        {suggestions.length > 0 && (
          <section
            className="mt-5 border-t border-[#dedfd5] pt-4"
            aria-label="Suggested products"
          >
            <h3 className="text-sm font-semibold">Possible missing items</h3>
            <p className="qx-sub mt-1">
              Check these local OCR suggestions against the receipt. Only added
              rows count toward the total.
            </p>
            <div className="mt-3 grid gap-2">
              {suggestions.map(({ raw_name, quantity, total_price, index }) => (
                <div
                  key={index}
                  className="flex items-center justify-between gap-3 rounded-lg bg-[#f4f5ee] px-3 py-2"
                >
                  <div className="min-w-0">
                    <div className="break-words text-sm font-medium">
                      {raw_name}
                    </div>
                    <div className="qx-small">
                      {quantity != null && total_price != null
                        ? `Qty ${quantity} · ${formatINR(total_price)} line total`
                        : "Enter quantity and line total after adding"}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="qx-btn shrink-0"
                    disabled={busy}
                    aria-label={`Add suggested product ${raw_name}`}
                    onClick={() => {
                      setItems((rows) => [
                        ...rows,
                        {
                          raw_name,
                          quantity: String(quantity ?? ""),
                          total_price: String(total_price ?? ""),
                          suggestionIndex: index,
                        },
                      ]);
                      touch();
                    }}
                  >
                    <Plus size={14} /> Add
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
      <div className="qx-panel-section">
        <div className="qx-panel-head">
          <h2>Receipt totals</h2>
          <button
            className="qx-btn"
            onClick={() => {
              setAmounts((a) => ({ ...a, subtotal: itemSum.toFixed(2) }));
              touch();
            }}
          >
            Use item sum
          </button>
        </div>
        <div className="qx-editor-grid">
          {fields.map(([key, label]) => (
            <label key={key} className="qx-field">
              {label}
              <input
                type="number"
                min={0}
                step="0.01"
                className="qx-input"
                value={amounts[key]}
                onChange={(e) => {
                  setAmounts((a) => ({ ...a, [key]: e.target.value }));
                  touch();
                }}
              />
            </label>
          ))}
        </div>
        <div
          className={
            "rounded-lg p-4 mt-5 " +
            (reconciled ? "bg-[#e9ede2]" : "bg-[#f8e9df]")
          }
        >
          <div className="flex flex-wrap justify-between gap-3">
            <span className="qx-sub">
              Calculated total{" "}
              <strong>{hasItems ? formatINR(computed) : "Unavailable"}</strong>
            </span>
            <span
              className="font-semibold"
              style={{ color: reconciled ? "#47725e" : "#b24733" }}
            >
              {!hasItems
                ? "Add missing line items"
                : reconciled
                  ? "Totals reconcile"
                  : "Difference " + formatINR(Math.abs(delta))}
            </span>
          </div>
          <p className="qx-small mt-1">
            Grand total and item subtotal must agree within 1 rupee.
          </p>
        </div>
        {error && (
          <div className="mt-4">
            <Notice>{error}</Notice>
          </div>
        )}
        <label className="flex items-start gap-3 mt-5 text-sm select-none">
          <input
            type="checkbox"
            className="mt-1 accent-[#233e34]"
            checked={checked}
            onChange={(e) => setChecked(e.target.checked)}
          />{" "}
          I have checked these details against the original receipt.
        </label>
        <div className="flex flex-wrap justify-between gap-3 mt-5">
          <button
            className="qx-btn danger"
            disabled={busy}
            onClick={() => void remove()}
          >
            <Trash2 size={15} /> Delete receipt
          </button>
          <button
            className="qx-btn primary"
            disabled={busy || !checked || !validDraft || !reconciled}
            onClick={() => void save()}
          >
            <Check size={16} />
            {busy ? "Saving..." : "Verify receipt"}
          </button>
        </div>
      </div>
    </section>
  );
}

export default function ReviewPage() {
  const { stats, refresh } = useLedger();
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const { orders, hasNext, loading, error } = usePagedOrders({
    page,
    needsReview: true,
    pageSize: 12,
  });
  const order = orders.find((o) => o.order_id === selected) ?? orders[0];
  const canLeave = () =>
    !dirty || window.confirm("Discard unsaved changes to this receipt?");
  return (
    <>
      <PageHeader
        title="Needs a closer look."
        description="Review extraction and arithmetic issues before they enter your analytics."
        action={
          <span className="qx-chip warn">
            {stats?.needs_review_count ?? 0} pending
          </span>
        }
      />
      {error ? (
        <Notice>{error}</Notice>
      ) : loading ? (
        <Loading label="Loading review queue" />
      ) : orders.length === 0 ? (
        <EmptyState
          title="All caught up"
          description="No receipts are waiting for verification."
          icon={<CheckCircle2 size={24} />}
        />
      ) : (
        <div className="qx-review-grid">
          <section className="qx-panel">
            <div className="qx-panel-section !pb-2">
              <h2>Review queue</h2>
              <p className="qx-sub mt-1">Select a receipt to inspect.</p>
            </div>
            <div className="qx-review-list">
              {orders.map((o) => (
                <button
                  key={o.order_id}
                  className={
                    "qx-review-choice " +
                    (order?.order_id === o.order_id ? "active" : "")
                  }
                  onClick={() => {
                    if (order?.order_id === o.order_id || canLeave()) {
                      setSelected(o.order_id);
                      setDirty(false);
                    }
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <PlatformBadge platform={o.platform} />
                    <span className="qx-small">{receiptDateLabel(o)}</span>
                  </div>
                  <div className="font-semibold text-sm truncate">
                    {receiptLabel(o)}
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="qx-small">
                      {o.review_reasons?.length ?? 0} issues
                    </span>
                    <span className="qx-number text-sm">
                      {formatINR(o.grand_total)}
                    </span>
                  </div>
                </button>
              ))}
            </div>
            <Pagination
              page={page}
              hasNext={hasNext}
              loading={loading}
              onChange={(p) => {
                if (canLeave()) {
                  setPage(p);
                  setSelected(null);
                  setDirty(false);
                }
              }}
            />
          </section>
          {order && (
            <ReviewEditor
              key={order.order_id}
              order={order}
              onDirty={() => setDirty(true)}
              onDone={async () => {
                setDirty(false);
                setSelected(null);
                if (orders.length === 1 && page > 0) setPage(page - 1);
                await refresh();
              }}
            />
          )}
        </div>
      )}
    </>
  );
}
