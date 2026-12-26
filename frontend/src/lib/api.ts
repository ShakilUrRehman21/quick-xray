import type {
  InflationItem,
  MonthlyFeeStat,
  MonthlySpend,
  OverviewStats,
  ParsedOrder,
  Platform,
  PlatformStat,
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
      if (typeof body.detail === "string") detail = body.detail;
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

export function fetchMonthlySpend(): Promise<MonthlySpend[]> {
  return requestJson<MonthlySpend[]>("/stats/spend");
}

export function fetchMonthlyFees(): Promise<MonthlyFeeStat[]> {
  return requestJson<MonthlyFeeStat[]>("/stats/fees");
}

export function fetchInflationStats(): Promise<InflationItem[]> {
  return requestJson<InflationItem[]>("/stats/inflation");
}

export function fetchPlatformStats(): Promise<PlatformStat[]> {
  return requestJson<PlatformStat[]>("/stats/platforms");
}

export function fetchOrders(
  options: {
    needsReview?: boolean;
    limit?: number;
    offset?: number;
    platform?: Platform;
    search?: string;
    signal?: AbortSignal;
  } = {},
): Promise<ParsedOrder[]> {
  const params = new URLSearchParams();
  if (options.needsReview !== undefined)
    params.set("needs_review", String(options.needsReview));
  params.set("limit", String(options.limit ?? 50));
  params.set("offset", String(options.offset ?? 0));
  if (options.platform) params.set("platform", options.platform);
  if (options.search) params.set("search", options.search);
  return requestJson<ParsedOrder[]>(`/orders?${params}`, {
    signal: options.signal,
  });
}

export function deleteOrder(orderId: string): Promise<{ status: string }> {
  return requestJson(`/orders/${encodeURIComponent(orderId)}`, {
    method: "DELETE",
  });
}

export type UploadOutcome =
  | { status: "parsed"; data: UploadResponse }
  | { status: "review"; data: UploadResponse }
  | { status: "duplicate"; message: string }
  | { status: "error"; message: string };

export async function uploadInvoice(
  file: File,
  platform?: Platform,
): Promise<UploadOutcome> {
  const formData = new FormData();
  formData.append("file", file);

  let res: Response;
  try {
    res = await fetch(
      `${API_BASE}/upload${platform ? "?platform=" + platform : ""}`,
      { method: "POST", body: formData },
    );
  } catch {
    return {
      status: "error",
      message: "Could not reach the local receipt server. Retry this file.",
    };
  }

  if (res.status === 409) {
    let detail = "Duplicate invoice skipped";
    try {
      const body = (await res.json()) as { detail?: string };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // ignore
    }
    return { status: "duplicate", message: detail };
  }

  if (!res.ok) {
    let detail = `Upload failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (typeof body.detail === "string") detail = body.detail;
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
  payload: ReviewUpdatePayload,
): Promise<{ order_id: string; needs_review: boolean }> {
  return requestJson<{ order_id: string; needs_review: boolean }>(
    `/orders/${encodeURIComponent(orderId)}/review`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

export function seedDemoOrders(): Promise<{ inserted: number }> {
  return requestJson<{ inserted: number }>("/demo/seed", {
    method: "POST",
  });
}

export function resetLedger(
  expectedCount: number,
): Promise<{ deleted: number }> {
  return requestJson(`/orders?expected_count=${expectedCount}`, {
    method: "DELETE",
  });
}

export function resetDemoOrders(): Promise<{ status: string }> {
  return requestJson<{ status: string }>("/demo/reset", {
    method: "DELETE",
  });
}
