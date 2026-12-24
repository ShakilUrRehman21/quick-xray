import { PLATFORM_META } from "@/lib/format";
import type { Platform } from "@/lib/types";

export function PlatformBadge({platform}: {platform:Platform}) {
  const letter = platform === "blinkit" ? "B" : platform === "zepto" ? "Z" : "S";
  return <span className="qx-platform"><span className={"qx-platform-avatar "+platform}>{letter}</span>{PLATFORM_META[platform].label}</span>;
}
