import { CircleAlert, FileText, Loader2 } from "lucide-react";
import { formatINR, formatShortDate } from "@/lib/format";
import type { ReactNode } from "react";
import type { ParsedOrder } from "@/lib/types";

export function PageHeader({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="qx-pagehead">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
  );
}
export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="qx-panel qx-empty">
      <div className="qx-empty-icon">{icon ?? <FileText size={23} />}</div>
      <h2>{title}</h2>
      <p>{description}</p>
      {action}
    </div>
  );
}
export function Loading({ label = "Loading your ledger" }: { label?: string }) {
  return (
    <div className="qx-panel qx-empty">
      <Loader2 className="animate-spin" size={23} />
      <p>{label}...</p>
    </div>
  );
}
export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="qx-alert">
      <CircleAlert size={16} className="shrink-0" />
      <span className="flex-1">{children}</span>
    </div>
  );
}
export function receiptLabel(order: ParsedOrder) {
  return (
    order.receipt_number ??
    (order.order_id.includes("-REVIEW-")
      ? "Unknown receipt number"
      : order.order_id)
  );
}
export function receiptDateLabel(order: ParsedOrder) {
  if (order.receipt_month_day) {
    return new Date(
      "2000-" + order.receipt_month_day + "T00:00:00Z",
    ).toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      timeZone: "UTC",
    });
  }
  return order.review_reasons?.includes("Receipt date not found")
    ? "Date unknown"
    : formatShortDate(order.order_date);
}
export function FeeBreakdown({
  handling,
  delivery,
  surge,
}: {
  handling: number;
  delivery: number;
  surge: number;
}) {
  const rows = [
    { label: "Delivery", value: delivery, color: "#47725e" },
    { label: "Handling", value: handling, color: "#a4b898" },
    { label: "Surge & small cart", value: surge, color: "#c54e34" },
  ];
  const total = rows.reduce((a, r) => a + r.value, 0);
  return (
    <>
      <div className="qx-bar" aria-label="Fee composition">
        {rows.map((r) => (
          <span
            key={r.label}
            style={{
              width: total ? (r.value / total) * 100 + "%" : "0%",
              background: r.color,
            }}
          />
        ))}
      </div>
      <div className="qx-bar-legend">
        {rows.map((r) => (
          <div key={r.label}>
            <span className="qx-line-label">
              <i style={{ background: r.color }} />
              {r.label}
            </span>
            <span className="qx-number">{formatINR(r.value)}</span>
          </div>
        ))}
      </div>
    </>
  );
}
export function ReceiptAmounts({ order }: { order: ParsedOrder }) {
  const rows = [
    ["Items subtotal", order.subtotal],
    ["Handling / packaging / platform", order.handling_fee],
    ["Delivery", order.delivery_fee],
    ["Surge", order.surge_fee],
    ["Tax", order.tax],
    ["Discount", -order.discount],
  ];
  return (
    <div>
      {rows.map(([label, value]) => (
        <div className="qx-detail-row" key={String(label)}>
          <span className="qx-sub">{label}</span>
          <span>{formatINR(Number(value))}</span>
        </div>
      ))}
      <div className="qx-detail-row font-semibold">
        <span>Paid</span>
        <span>{formatINR(order.grand_total)}</span>
      </div>
    </div>
  );
}
export const chartTooltip = {
  background: "#fffefa",
  border: "1px solid #dedfd5",
  borderRadius: 7,
  boxShadow: "0 4px 16px #172a1c12",
  fontSize: 12,
  color: "#202c28",
};

export function extractionLabel(order: ParsedOrder) {
  return {
    pdf: "PDF text",
    ocr: "OCR (image or scan)",
    mixed: "Mixed PDF / OCR",
    sample: "Sample",
    unknown: "Imported receipt",
  }[order.extraction_method ?? "unknown"];
}
