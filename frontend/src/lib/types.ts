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
}
