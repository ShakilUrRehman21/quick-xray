import { PLATFORM_META } from "@/lib/format";
import type { Platform } from "@/lib/types";

export function PlatformBadge({ platform }: { platform: Platform }) {
  const meta = PLATFORM_META[platform];
  return (
    <span
      className={`inline-flex items-center border px-2 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wider ${meta.bg} ${meta.text} ${meta.border}`}
    >
      {meta.label}
    </span>
  );
}
