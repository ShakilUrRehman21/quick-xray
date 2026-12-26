import Link from "next/link";
import {
  Check,
  ChevronDown,
  ChevronRight,
  FileText,
  Trash2,
} from "lucide-react";
import { PlatformBadge } from "@/components/PlatformBadge";
import {
  ReceiptAmounts,
  receiptLabel,
  receiptDateLabel,
  extractionLabel,
} from "@/components/Design";
import { formatINR } from "@/lib/format";
import type { ParsedOrder } from "@/lib/types";

type ReceiptRowProps = {
  order: ParsedOrder;
  opened: boolean;
  deleting: boolean;
  onToggle: () => void;
  onDelete: () => void;
};

export function ReceiptRow({
  order,
  opened,
  deleting,
  onToggle,
  onDelete,
}: ReceiptRowProps) {
  const fees = order.handling_fee + order.delivery_fee + order.surge_fee;
  return (
    <>
      <tr className="interactive" onClick={() => onToggle()}>
        <td>
          <button
            type="button"
            className="text-left font-semibold"
            onClick={(e) => {
              e.stopPropagation();
              onToggle();
            }}
            aria-expanded={opened}
          >
            {receiptLabel(order)}
          </button>
          <p className="qx-small mt-1">
            {order.line_items.length} items · {extractionLabel(order)}
          </p>
        </td>
        <td>
          <PlatformBadge platform={order.platform} />
        </td>
        <td>{receiptDateLabel(order)}</td>
        <td className="right">{formatINR(fees)}</td>
        <td className="right font-semibold">{formatINR(order.grand_total)}</td>
        <td>
          {order.needs_review ? (
            <span className="qx-chip warn">Needs review</span>
          ) : (
            <span className="qx-chip">
              <Check size={12} /> Verified
            </span>
          )}
        </td>
        <td>
          {opened ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </td>
      </tr>
      {opened && (
        <tr className="expanded">
          <td colSpan={7}>
            <div className="qx-detail">
              <div className="qx-detail-block">
                <div className="flex items-center justify-between mb-2">
                  <h2>Line items</h2>
                  <FileText size={17} className="text-[#778675]" />
                </div>
                {order.line_items.length ? (
                  order.line_items.map((i, index) => (
                    <div className="qx-detail-row" key={index}>
                      <div>
                        {i.raw_name}
                        <p className="qx-small mt-1">
                          {i.quantity} × {formatINR(i.unit_price)}
                        </p>
                      </div>
                      <span>{formatINR(i.total_price)}</span>
                    </div>
                  ))
                ) : (
                  <p className="qx-sub">No items extracted.</p>
                )}
              </div>
              <div className="qx-detail-block">
                <h2>Receipt breakdown</h2>
                <ReceiptAmounts order={order} />
                <div className="flex flex-wrap gap-2 mt-3">
                  {order.needs_review && (
                    <Link href="/review" className="qx-btn primary">
                      Review receipt
                    </Link>
                  )}
                  <button
                    className="qx-btn danger"
                    disabled={deleting}
                    onClick={onDelete}
                  >
                    <Trash2 size={14} />
                    Delete
                  </button>
                </div>
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}
