"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Database,
  LayoutGrid,
  Search,
  TrendingUp,
  Upload,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useLedger } from "@/components/LedgerContext";
import { PlatformBadge } from "@/components/PlatformBadge";
import { formatINR } from "@/lib/format";

export function CommandPalette() {
  const router = useRouter();
  const {
    commandOpen,
    setCommandOpen,
    setUploadOpen,
    orders,
    seedDemo,
    stats,
  } = useLedger();
  const [query, setQuery] = useState("");

  const matchingOrders = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return orders.slice(0, 4);
    return orders
      .filter(
        (o) =>
          o.order_id.toLowerCase().includes(q) ||
          o.platform.toLowerCase().includes(q) ||
          o.line_items.some(
            (i) =>
              i.raw_name.toLowerCase().includes(q) ||
              i.canonical_name.toLowerCase().includes(q)
          )
      )
      .slice(0, 6);
  }, [orders, query]);

  const navigate = (href: string) => {
    setCommandOpen(false);
    setQuery("");
    router.push(href);
  };

  return (
    <AnimatePresence>
      {commandOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setCommandOpen(false)}
            className="fixed inset-0 bg-[#181615]/45 backdrop-blur-xs"
          />

          <motion.div
            initial={{ opacity: 0, y: -10, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -10, scale: 0.98 }}
            transition={{ duration: 0.16, ease: [0.2, 0, 0, 1] }}
            role="dialog"
            aria-label="Command Palette"
            className="relative z-10 w-full max-w-xl border border-[#181615] bg-white text-[#181615] shadow-2xl"
          >
            <div className="flex items-center border-b border-[#e4ddd0] px-3.5 py-2.5">
              <Search className="h-4 w-4 text-[#78716c]" />
              <input
                type="text"
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Jump to view, search order ID, or type item name..."
                className="ml-2.5 w-full bg-transparent font-mono text-xs text-[#181615] placeholder:text-[#78716c] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setCommandOpen(false)}
                className="border border-[#e4ddd0] p-1 text-[#78716c] hover:text-[#181615]"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="max-h-[60vh] overflow-y-auto divide-y divide-[#e4ddd0]">
              <div className="p-2">
                <p className="px-2 py-1 font-mono text-[10px] uppercase tracking-widest text-[#78716c]">
                  Navigation &amp; Actions
                </p>
                <div className="mt-1 grid grid-cols-1 gap-1 sm:grid-cols-2">
                  <button
                    type="button"
                    onClick={() => navigate("/")}
                    className="flex items-center justify-between px-2.5 py-2 text-left text-xs text-[#181615] hover:bg-[#047857] hover:text-white"
                  >
                    <span className="inline-flex items-center gap-2 font-medium">
                      <LayoutGrid className="h-3.5 w-3.5" />
                      Overview &amp; 3D Stage
                    </span>
                    <ArrowRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/fees")}
                    className="flex items-center justify-between px-2.5 py-2 text-left text-xs text-[#181615] hover:bg-[#047857] hover:text-white"
                  >
                    <span className="inline-flex items-center gap-2 font-medium">
                      <BarChart3 className="h-3.5 w-3.5" />
                      Hidden Fee X-Ray
                    </span>
                    <ArrowRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/inflation")}
                    className="flex items-center justify-between px-2.5 py-2 text-left text-xs text-[#181615] hover:bg-[#047857] hover:text-white"
                  >
                    <span className="inline-flex items-center gap-2 font-medium">
                      <TrendingUp className="h-3.5 w-3.5" />
                      Personal Inflation
                    </span>
                    <ArrowRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate("/review")}
                    className="flex items-center justify-between px-2.5 py-2 text-left text-xs text-[#181615] hover:bg-[#047857] hover:text-white"
                  >
                    <span className="inline-flex items-center gap-2 font-medium">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      Review Queue ({stats?.needs_review_count ?? 0})
                    </span>
                    <ArrowRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCommandOpen(false);
                      setUploadOpen(true);
                    }}
                    className="flex items-center justify-between px-2.5 py-2 text-left text-xs text-[#181615] hover:bg-[#047857] hover:text-white"
                  >
                    <span className="inline-flex items-center gap-2 font-medium">
                      <Upload className="h-3.5 w-3.5" />
                      Open PDF Uploader
                    </span>
                    <ArrowRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCommandOpen(false);
                      void seedDemo();
                    }}
                    className="flex items-center justify-between px-2.5 py-2 text-left text-xs text-[#181615] hover:bg-[#047857] hover:text-white"
                  >
                    <span className="inline-flex items-center gap-2 font-medium">
                      <Database className="h-3.5 w-3.5" />
                      Load Sample Dataset
                    </span>
                    <ArrowRight className="h-3 w-3" />
                  </button>
                </div>
              </div>

              {matchingOrders.length > 0 && (
                <div className="p-2">
                  <p className="px-2 py-1 font-mono text-[10px] uppercase tracking-widest text-[#78716c]">
                    Matching Orders
                  </p>
                  <div className="mt-1 divide-y divide-[#e4ddd0]">
                    {matchingOrders.map((order) => (
                      <button
                        key={order.order_id}
                        type="button"
                        onClick={() =>
                          navigate(order.needs_review ? "/review" : "/")
                        }
                        className="flex w-full items-center justify-between px-2.5 py-2 text-left hover:bg-[#f2ede4]"
                      >
                        <div className="flex items-center gap-2.5">
                          <span className="font-mono text-xs font-semibold text-[#181615]">
                            {order.order_id}
                          </span>
                          <PlatformBadge platform={order.platform} />
                          <span className="hidden font-mono text-[11px] text-[#78716c] sm:inline">
                            {order.line_items.length} items
                          </span>
                        </div>
                        <span className="font-mono text-xs font-semibold text-[#181615] tabular-nums">
                          {formatINR(order.grand_total)}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
