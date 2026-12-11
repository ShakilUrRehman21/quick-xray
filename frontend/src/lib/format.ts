import type { Platform } from "./types";

export function formatINR(value: number): string {
  return `₹${value.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatShortDate(iso: string): string {
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatMonthLabel(ym: string): string {
  const [year, month] = ym.split("-");
  const date = new Date(Number(year), Number(month) - 1, 1);
  if (Number.isNaN(date.getTime())) return ym;
  return date.toLocaleDateString("en-IN", {
    month: "short",
    year: "2-digit",
  });
}

export const PLATFORM_META: Record<
  Platform,
  { label: string; bg: string; text: string; border: string; hex: string }
> = {
  blinkit: {
    label: "Blinkit",
    bg: "bg-[#EAB308]/15",
    text: "text-[#854D0E]",
    border: "border-[#EAB308]/50",
    hex: "#EAB308",
  },
  zepto: {
    label: "Zepto",
    bg: "bg-[#7C3AED]/10",
    text: "text-[#6D28D9]",
    border: "border-[#7C3AED]/35",
    hex: "#7C3AED",
  },
  swiggy: {
    label: "Swiggy",
    bg: "bg-[#EA580C]/10",
    text: "text-[#C2410C]",
    border: "border-[#EA580C]/40",
    hex: "#EA580C",
  },
};
