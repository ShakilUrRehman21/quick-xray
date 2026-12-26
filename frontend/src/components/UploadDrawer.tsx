"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  CheckCircle2,
  Copy,
  FileUp,
  Loader2,
  RefreshCw,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useLedger } from "./LedgerContext";
import { uploadInvoice } from "@/lib/api";
import { formatINR } from "@/lib/format";
import type { Platform } from "@/lib/types";
import { receiptLabel } from "./Design";

type Row = {
  id: string;
  file: File;
  state: "waiting" | "uploading" | "parsed" | "review" | "duplicate" | "error";
  detail: string;
};
const supportedTypes = new Set([
  "application/pdf",
  "image/png",
  "image/jpeg",
  "image/webp",
]);
const supportedExtension = /\.(pdf|png|jpe?g|webp)$/i;
export function UploadDrawer() {
  const { uploadOpen, setUploadOpen, refresh } = useLedger();
  const [queue, setQueue] = useState<Row[]>([]);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [platform, setPlatform] = useState<Platform | "auto">("auto");
  const running = useRef(false);
  const input = useRef<HTMLInputElement | null>(null);
  const update = (id: string, changes: Partial<Row>) =>
    setQueue((prev) =>
      prev.map((r) => (r.id === id ? { ...r, ...changes } : r)),
    );
  async function process(rows: Row[]) {
    if (running.current || !rows.length) return;
    running.current = true;
    setBusy(true);
    try {
      for (const row of rows) {
        if (
          !supportedExtension.test(row.file.name) &&
          !supportedTypes.has(row.file.type)
        ) {
          update(row.id, {
            state: "error",
            detail: "Use a PDF, PNG, JPG, JPEG or WebP receipt.",
          });
          continue;
        }
        if (row.file.size === 0) {
          update(row.id, { state: "error", detail: "This file is empty." });
          continue;
        }
        if (row.file.size > 15 * 1024 * 1024) {
          update(row.id, {
            state: "error",
            detail: "File exceeds the 15 MB limit.",
          });
          continue;
        }
        update(row.id, {
          state: "uploading",
          detail: "Extracting and checking totals...",
        });
        try {
          const result = await uploadInvoice(
            row.file,
            platform === "auto" ? undefined : platform,
          );
          if (result.status === "parsed") {
            update(row.id, {
              state: "parsed",
              detail:
                receiptLabel(result.data.order) +
                " · " +
                formatINR(result.data.order.grand_total),
            });
          } else if (result.status === "review") {
            update(row.id, {
              state: "review",
              detail:
                result.data.order.review_reasons?.[0] ??
                "Review the extracted receipt.",
            });
          } else {
            update(row.id, { state: result.status, detail: result.message });
          }
        } catch (err) {
          update(row.id, {
            state: "error",
            detail: err instanceof Error ? err.message : "Import failed.",
          });
        }
      }
    } finally {
      running.current = false;
      setBusy(false);
      await refresh();
    }
  }
  function add(files: FileList | null) {
    if (running.current || !files?.length) return;
    const rows: Array<Row> = Array.from(files).map((file, i) => ({
      id: Date.now() + "-" + i + "-" + file.name,
      file,
      state: "waiting",
      detail: "Waiting to process",
    }));
    setQueue((prev) => [...rows, ...prev]);
    void process(rows);
  }
  const failed = queue.filter((r) => r.state === "error");
  const needsReview = queue.filter((r) => r.state === "review").length;
  return (
    <AnimatePresence>
      {uploadOpen && (
        <div className="qx-overlay">
          <motion.button
            aria-label="Close importer"
            className="absolute inset-0 bg-transparent cursor-default"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setUploadOpen(false)}
          />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-label="Import receipts"
            className="qx-drawer relative"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 370, damping: 39 }}
          >
            <div className="p-6 border-b border-[#dedfd5] flex items-start justify-between gap-3">
              <div>
                <h2 className="text-[28px] tracking-tight font-semibold">
                  Import receipts
                </h2>
                <p className="qx-sub mt-1">
                  Blinkit, Zepto and Swiggy receipts.
                </p>
              </div>
              <button
                className="qx-btn quiet !p-2"
                aria-label="Close"
                onClick={() => setUploadOpen(false)}
              >
                <X size={20} />
              </button>
            </div>
            <div className="p-6">
              <label className="qx-field mb-4">
                Receipt app
                <select
                  className="qx-select"
                  value={platform}
                  disabled={busy}
                  onChange={(e) =>
                    setPlatform(e.target.value as Platform | "auto")
                  }
                >
                  <option value="auto">Auto-detect</option>
                  <option value="blinkit">Blinkit</option>
                  <option value="zepto">Zepto</option>
                  <option value="swiggy">Swiggy / Instamart</option>
                </select>
              </label>
              <button
                className={"qx-drop w-full " + (drag ? "drag" : "")}
                disabled={busy}
                onClick={() => input.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  if (!busy) setDrag(true);
                }}
                onDragLeave={() => setDrag(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDrag(false);
                  add(e.dataTransfer.files);
                }}
              >
                <span className="qx-empty-icon mb-3">
                  <FileUp size={23} />
                </span>
                <span className="font-semibold">
                  Drop receipts here or browse files
                </span>
                <span className="qx-sub mt-2">
                  PDF, PNG, JPG or WebP · up to 15 MB each
                </span>
              </button>
              <input
                ref={input}
                type="file"
                multiple
                accept="application/pdf,image/png,image/jpeg,image/webp,.pdf,.png,.jpg,.jpeg,.webp"
                hidden
                onChange={(e) => {
                  add(e.target.files);
                  e.target.value = "";
                }}
              />
              <p className="qx-small mt-3">
                Photos, screenshots and scanned PDFs use local OCR. For best
                results, include the whole receipt and keep the amounts clear.
              </p>
              {queue.length > 0 && (
                <section className="qx-panel mt-6">
                  <div className="qx-panel-section !pb-3 flex justify-between items-center gap-2">
                    <h2>
                      Import queue{" "}
                      <span className="qx-small">({queue.length})</span>
                    </h2>
                    <button
                      className="qx-btn quiet !p-1"
                      disabled={busy}
                      onClick={() => setQueue([])}
                    >
                      Clear history
                    </button>
                  </div>
                  <div className="divide-y divide-[#dedfd5]">
                    {queue.map((row) => (
                      <div
                        className="p-4 flex items-start justify-between gap-3"
                        key={row.id}
                      >
                        <div className="min-w-0">
                          <div className="text-sm font-semibold truncate">
                            {row.file.name}
                          </div>
                          <p className="qx-small mt-1">{row.detail}</p>
                        </div>
                        {row.state === "parsed" ? (
                          <CheckCircle2
                            size={18}
                            className="text-[#47725e] shrink-0"
                          />
                        ) : row.state === "duplicate" ? (
                          <Copy size={17} className="text-[#9c7638] shrink-0" />
                        ) : row.state === "uploading" ? (
                          <Loader2
                            size={18}
                            className="animate-spin text-[#47725e] shrink-0"
                          />
                        ) : row.state === "waiting" ? (
                          <span className="qx-small">Queued</span>
                        ) : (
                          <AlertCircle
                            size={18}
                            className="text-[#c54e34] shrink-0"
                          />
                        )}
                      </div>
                    ))}
                  </div>
                  <div className="p-3 border-t border-[#dedfd5] flex gap-2 flex-wrap">
                    {failed.length > 0 && (
                      <button
                        className="qx-btn"
                        disabled={busy}
                        onClick={() => void process(failed)}
                      >
                        <RefreshCw size={14} /> Retry failed
                      </button>
                    )}
                    {needsReview > 0 && (
                      <Link
                        href="/review"
                        className="qx-btn primary"
                        onClick={() => setUploadOpen(false)}
                      >
                        Review {needsReview} receipt
                        {needsReview === 1 ? "" : "s"}
                      </Link>
                    )}
                  </div>
                </section>
              )}
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
