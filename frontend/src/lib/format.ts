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
    bg: "bg-[#FEF9C3]",
    text: "text-[#854D0E]",
    border: "border-[#FACC15]",
    hex: "#CA8A04",
  },
  zepto: {
    label: "Zepto",
    bg: "bg-[#F3E8FF]",
    text: "text-[#581C87]",
    border: "border-[#C084FC]",
    hex: "#7E22CE",
  },
  swiggy: {
    label: "Swiggy",
    bg: "bg-[#FFEDD5]",
    text: "text-[#9A3412]",
    border: "border-[#FB923C]",
    hex: "#EA580C",
  },
};
