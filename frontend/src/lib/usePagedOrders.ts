"use client";

import { useEffect, useState } from "react";
import { fetchOrders } from "./api";
import { useLedger } from "@/components/LedgerContext";
import type { ParsedOrder, Platform } from "./types";

export function usePagedOrders({ page = 0, pageSize = 25, platform, search = "", needsReview, enabled = true }: {
  page?: number; pageSize?: number; platform?: Platform; search?: string; needsReview?: boolean; enabled?: boolean;
}) {
  const { version } = useLedger();
  const key = JSON.stringify([page, pageSize, platform, search, needsReview, version, enabled]);
  const [result, setResult] = useState<{ key: string; orders: ParsedOrder[]; error: string | null }>({key:"", orders:[], error:null});
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void fetchOrders({ limit: pageSize + 1, offset: page * pageSize, platform, search: search.trim(), needsReview, signal: controller.signal })
        .then((orders) => { if (!controller.signal.aborted) setResult({key, orders, error:null}); })
        .catch((err: unknown) => {
          if (!controller.signal.aborted) setResult({key, orders:[], error: err instanceof Error ? err.message : "Could not load receipts"});
        });
    }, search ? 180 : 0);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [key, enabled, pageSize, page, platform, search, needsReview]);
  const current = result.key === key;
  return { orders: current ? result.orders.slice(0, pageSize) : [],
    hasNext: current && result.orders.length > pageSize, loading: enabled && !current,
    error: current ? result.error : null };
}
