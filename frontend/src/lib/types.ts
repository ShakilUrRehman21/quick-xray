export type Platform = "blinkit" | "zepto" | "swiggy";

export interface LineItem {
  raw_name: string;
  canonical_name: string;
  quantity: number;
  unit_price: number;
  total_price: number;
}

export interface ParsedOrder {
  order_id: string;
  platform: Platform;
  order_date: string;
  receipt_month_day?: string | null;
  subtotal: number;
  handling_fee: number;
  delivery_fee: number;
  surge_fee: number;
  tax: number;
  discount: number;
  grand_total: number;
  line_items: LineItem[];
  needs_review: boolean;
  file_hash: string;
  receipt_number?: string | null;
  extraction_method?: "pdf" | "ocr" | "mixed" | "sample" | "unknown";
  review_reasons?: string[];
  item_suggestions?: {
    raw_name: string;
    quantity: number | null;
    total_price: number | null;
  }[];
}

export interface UploadResponse {
  order: ParsedOrder;
  is_valid: boolean;
  delta: number;
  message: string;
}

export interface OverviewStats {
  total_spend: number;
  total_orders: number;
  total_hidden_fees: number;
  hidden_fee_pct: number;
  needs_review_count: number;
  demo_count: number;
}

export interface MonthlyFeeStat {
  month: string;
  platform: Platform;
  handling_fee: number;
  delivery_fee: number;
  surge_fee: number;
  discount: number;
}

export interface InflationHistoryPoint {
  date: string;
  platform: Platform;
  unit_price: number;
}

export interface InflationItem {
  canonical_name: string;
  comparable_unit?: string;
  purchase_count: number;
  first_unit_price: number;
  latest_unit_price: number;
  pct_change: number;
  cheapest_platform: Platform;
  history: InflationHistoryPoint[];
}

export interface ReviewUpdatePayload {
  needs_review: boolean;
  subtotal?: number;
  handling_fee?: number;
  delivery_fee?: number;
  surge_fee?: number;
  tax?: number;
  discount?: number;
  grand_total?: number;
  order_date?: string;
  receipt_number?: string;
  line_items?: { raw_name: string; quantity: number; total_price: number }[];
}

export interface PlatformStat {
  platform: Platform;
  count: number;
  spend: number;
  handling: number;
  delivery: number;
  surge: number;
  discount: number;
}

export interface MonthlySpend {
  month: string;
  spend: number;
  fees: number;
  count: number;
}
