"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  CopyX,
  FileUp,
  Loader2,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useLedger } from "@/components/LedgerContext";
import { uploadInvoice, type UploadOutcome } from "@/lib/api";
import { formatINR } from "@/lib/format";

interface QueueRow {
  id: string;
  filename: string;
  state: "uploading" | "parsed" | "duplicate" | "review" | "error";
  detail: string;
}

export function UploadDrawer() {
  const { uploadOpen, setUploadOpen, refresh } = useLedger();
  const [isDragging, setIsDragging] = useState(false);
  const [queue, setQueue] = useState<QueueRow[]>([]);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList).filter(
      (f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf")
    );
    if (files.length === 0) return;

    const batch: QueueRow[] = files.map((f, i) => ({
      id: `${Date.now()}-${i}-${f.name}`,
      filename: f.name,
      state: "uploading",
      detail: "Extracting text / OCR and validating totals...",
    }));

    setQueue((prev) => [...batch, ...prev].slice(0, 15));

    for (let i = 0; i < files.length; i += 1) {
      const outcome: UploadOutcome = await uploadInvoice(files[i]);
      const rowId = batch[i].id;

      setQueue((prev) =>
        prev.map((row) => {
          if (row.id !== rowId) return row;
          if (outcome.status === "parsed") {
            return {
              ...row,
              state: "parsed",
              detail: `${outcome.data.order.platform.toUpperCase()} ${outcome.data.order.order_id} (${formatINR(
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
              detail: "Duplicate SHA-256 skipped",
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

    await refresh();
  };

  return (
    <AnimatePresence>
      {uploadOpen && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setUploadOpen(false)}
            className="fixed inset-0 bg-black/70 backdrop-blur-xs"
          />

          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 420, damping: 38 }}
            aria-label="Invoice PDF Ingestion Drawer"
            className="relative z-10 flex h-full w-full max-w-lg flex-col border-l border-[#2e354a] bg-[#0c0e14] text-zinc-100"
          >
            <div className="flex items-center justify-between border-b border-[#1e2230] bg-[#080a0f] px-5 py-4">
              <div>
                <p className="font-mono text-[10px] uppercase tracking-widest text-zinc-500">
                  Ingestion Pipeline
                </p>
                <h2 className="mt-0.5 font-mono text-sm font-semibold uppercase tracking-wider text-white">
                  Upload Invoice PDFs
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setUploadOpen(false)}
                aria-label="Close upload drawer"
                className="border border-[#262c3d] p-1.5 text-zinc-400 hover:border-zinc-100 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-5 space-y-5">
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
                onClick={() => inputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    inputRef.current?.click();
                  }
                }}
                className={`flex cursor-pointer flex-col items-center justify-center border-2 border-dashed px-6 py-10 text-center transition-colors ${
                  isDragging
                    ? "border-[#FACC15] bg-[#FACC15]/5"
                    : "border-[#2e354a] bg-[#080a0f] hover:border-zinc-400"
                }`}
              >
                <FileUp className="h-6 w-6 text-[#FACC15]" strokeWidth={1.5} />
                <p className="mt-3 text-sm font-medium text-white">
                  Drop Blinkit, Zepto, or Swiggy PDFs here
                </p>
                <p className="mt-1 font-mono text-xs text-zinc-400">
                  Supports digital tables and scanned PDFs via RapidOCR
                </p>
                <input
                  ref={inputRef}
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

              <div className="border border-[#1e2230] bg-[#080a0f] p-3.5 font-mono text-[11px] text-zinc-400 space-y-1">
                <p className="font-semibold uppercase tracking-wider text-zinc-200">
                  Pipeline Checks
                </p>
                <p>1. SHA-256 hash rejects duplicate invoices (HTTP 409)</p>
                <p>2. Platform parser normalizes item names across brands</p>
                <p>3. Validator flags mismatches greater than ₹1.00</p>
              </div>

              {queue.length > 0 && (
                <div className="border border-[#1e2230] bg-[#080a0f]">
                  <div className="flex items-center justify-between border-b border-[#1e2230] px-3.5 py-2">
                    <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-zinc-300">
                      Session Log ({queue.length})
                    </span>
                    <button
                      type="button"
                      onClick={() => setQueue([])}
                      className="font-mono text-[11px] uppercase tracking-wider text-zinc-500 hover:text-white"
                    >
                      Clear Log
                    </button>
                  </div>
                  <div className="divide-y divide-[#1e2230]">
                    {queue.map((item) => (
                      <div key={item.id} className="px-3.5 py-2.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="truncate font-mono font-medium text-zinc-100">
                            {item.filename}
                          </span>
                          {item.state === "uploading" && (
                            <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-zinc-400" />
                          )}
                          {item.state === "parsed" && (
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                          )}
                          {item.state === "duplicate" && (
                            <CopyX className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                          )}
                          {(item.state === "review" ||
                            item.state === "error") && (
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-rose-400" />
                          )}
                        </div>
                        <p
                          className={`mt-1 font-mono text-[11px] ${
                            item.state === "parsed"
                              ? "text-emerald-400"
                              : item.state === "duplicate"
                              ? "text-amber-400"
                              : item.state === "review" ||
                                item.state === "error"
                              ? "text-rose-400"
                              : "text-zinc-500"
                          }`}
                        >
                          {item.detail}
                        </p>
                        {item.state === "review" && (
                          <Link
                            href="/review"
                            onClick={() => setUploadOpen(false)}
                            className="mt-1.5 inline-block border border-rose-500/40 bg-rose-500/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-rose-300 hover:bg-rose-500/20"
                          >
                            Open Review Queue
                          </Link>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
