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
    bg: "bg-[#FACC15]/10",
    text: "text-[#FACC15]",
    border: "border-[#FACC15]/40",
    hex: "#FACC15",
  },
  zepto: {
    label: "Zepto",
    bg: "bg-[#C084FC]/10",
    text: "text-[#C084FC]",
    border: "border-[#C084FC]/40",
    hex: "#C084FC",
  },
  swiggy: {
    label: "Swiggy",
    bg: "bg-[#FB923C]/10",
    text: "text-[#FB923C]",
    border: "border-[#FB923C]/40",
    hex: "#FB923C",
  },
};
