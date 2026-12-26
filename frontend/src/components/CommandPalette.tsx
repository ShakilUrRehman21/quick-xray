"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  CircleAlert,
  ChartNoAxesCombined,
  Database,
  LayoutDashboard,
  ReceiptText,
  Search,
  Upload,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useLedger } from "./LedgerContext";
import { usePagedOrders } from "@/lib/usePagedOrders";
import { PlatformBadge } from "./PlatformBadge";
import { receiptLabel } from "./Design";
import { formatINR } from "@/lib/format";

export function CommandPalette() {
  const router = useRouter();
  const {
    commandOpen,
    setCommandOpen,
    setUploadOpen,
    setReceiptQuery,
    seedDemo,
  } = useLedger();
  const [query, setQuery] = useState("");
  const { orders, loading } = usePagedOrders({
    search: query,
    pageSize: 5,
    enabled: commandOpen,
  });
  const close = () => {
    setCommandOpen(false);
    setQuery("");
  };
  const go = (href: string) => {
    close();
    router.push(href);
  };
  const actions = [
    { label: "Overview", icon: LayoutDashboard, run: () => go("/") },
    { label: "Extra fees", icon: ReceiptText, run: () => go("/fees") },
    {
      label: "Price history",
      icon: ChartNoAxesCombined,
      run: () => go("/inflation"),
    },
    { label: "Needs review", icon: CircleAlert, run: () => go("/review") },
    {
      label: "Import receipts",
      icon: Upload,
      run: () => {
        close();
        setUploadOpen(true);
      },
    },
    {
      label: "Load sample receipts",
      icon: Database,
      run: () => {
        close();
        void seedDemo();
      },
    },
  ].filter(
    (a) => !query || a.label.toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <AnimatePresence>
      {commandOpen && (
        <div className="qx-overlay !justify-center !items-start pt-[12vh]">
          <button
            className="absolute inset-0 bg-transparent cursor-default"
            aria-label="Close search"
            onClick={close}
          />
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label="Search workspace"
            className="qx-command relative"
            initial={{ opacity: 0, y: -12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
          >
            <div className="flex items-center gap-3 p-4 border-b border-[#dedfd5]">
              <Search size={21} className="text-[#68736a]" />
              <input
                autoFocus
                aria-label="Search receipts or views"
                placeholder="Search receipts or go to a view"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="flex-1 min-w-0 outline-none bg-transparent text-sm"
              />
              <button
                className="qx-btn quiet !p-1"
                aria-label="Close"
                onClick={close}
              >
                <X size={19} />
              </button>
            </div>
            <div className="p-2">
              {actions.map((a) => (
                <button className="result" key={a.label} onClick={a.run}>
                  <span className="flex items-center gap-3 text-sm">
                    <a.icon size={17} className="text-[#47725e]" />
                    {a.label}
                  </span>
                  <ArrowRight size={14} />
                </button>
              ))}
            </div>
            <div className="border-t border-[#dedfd5] p-2">
              <p className="qx-small px-4 pt-2 pb-1">
                {query ? "Matching receipts" : "Recent receipts"}
              </p>
              {loading ? (
                <p className="qx-small p-4">Searching...</p>
              ) : orders.length === 0 ? (
                <p className="qx-small p-4">No receipts found.</p>
              ) : (
                orders.map((order) => (
                  <button
                    className="result"
                    key={order.order_id}
                    onClick={() => {
                      setReceiptQuery(order.receipt_number ?? order.order_id);
                      go("/");
                    }}
                  >
                    <div className="flex items-center gap-3">
                      <PlatformBadge platform={order.platform} />
                      <span className="text-sm">{receiptLabel(order)}</span>
                    </div>
                    <b className="text-sm">{formatINR(order.grand_total)}</b>
                  </button>
                ))
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
