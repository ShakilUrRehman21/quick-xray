import type {
  InflationItem,
  MonthlyFeeStat,
  OverviewStats,
  ParsedOrder,
  ReviewUpdatePayload,
  UploadResponse,
} from "./types";

const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function fetchOverviewStats(): Promise<OverviewStats> {
  return requestJson<OverviewStats>("/stats/overview");
}

export function fetchMonthlyFees(): Promise<MonthlyFeeStat[]> {
  return requestJson<MonthlyFeeStat[]>("/stats/fees");
}

export function fetchInflationStats(): Promise<InflationItem[]> {
  return requestJson<InflationItem[]>("/stats/inflation");
}

export function fetchOrders(needsReview?: boolean): Promise<ParsedOrder[]> {
  const query =
    needsReview === undefined ? "" : `?needs_review=${String(needsReview)}`;
  return requestJson<ParsedOrder[]>(`/orders${query}`);
}

export type UploadOutcome =
  | { status: "parsed"; data: UploadResponse }
  | { status: "review"; data: UploadResponse }
  | { status: "duplicate"; message: string }
  | { status: "error"; message: string };

export async function uploadInvoice(file: File): Promise<UploadOutcome> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE}/upload`, {
    method: "POST",
    body: formData,
  });

  if (res.status === 409) {
    let detail = "Duplicate invoice skipped";
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore
    }
    return { status: "duplicate", message: detail };
  }

  if (!res.ok) {
    let detail = `Upload failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore
    }
    return { status: "error", message: detail };
  }

  const data = (await res.json()) as UploadResponse;
  if (data.order.needs_review || !data.is_valid) {
    return { status: "review", data };
  }
  return { status: "parsed", data };
}

export function updateOrderReview(
  orderId: string,
  payload: ReviewUpdatePayload
): Promise<{ order_id: string; needs_review: boolean }> {
  return requestJson<{ order_id: string; needs_review: boolean }>(
    `/orders/${encodeURIComponent(orderId)}/review`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
}

export function seedDemoOrders(): Promise<{ inserted: number }> {
  return requestJson<{ inserted: number }>("/demo/seed", {
    method: "POST",
  });
}

export function resetAllOrders(): Promise<{ status: string }> {
  return requestJson<{ status: string }>("/demo/reset", {
    method: "DELETE",
  });
}
