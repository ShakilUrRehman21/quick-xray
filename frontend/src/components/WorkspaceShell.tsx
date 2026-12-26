"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ArrowUpRight,
  ChartNoAxesCombined,
  CircleAlert,
  LayoutDashboard,
  ReceiptText,
  ScanLine,
  Search,
  ShieldCheck,
  Upload,
  Trash2,
} from "lucide-react";
import { useLedger } from "./LedgerContext";
import { UploadDrawer } from "./UploadDrawer";
import { CommandPalette } from "./CommandPalette";

const nav = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/fees", label: "Extra fees", icon: ReceiptText },
  { href: "/inflation", label: "Price history", icon: ChartNoAxesCombined },
  { href: "/review", label: "Review", icon: CircleAlert },
];

function Brand() {
  return (
    <>
      <span className="qx-brandmark">
        <ScanLine size={20} strokeWidth={2.2} />
      </span>
      <span>
        quick<span style={{ color: "var(--accent)" }}>x</span>ray
        <span style={{ color: "var(--accent)" }}>.</span>
      </span>
    </>
  );
}
export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    stats,
    apiOnline,
    seeding,
    setUploadOpen,
    setCommandOpen,
    resetDemo,
    refresh,
    error,
  } = useLedger();
  const links = nav.map(({ href, label, icon: Icon }) => (
    <Link
      key={href}
      className={"qx-navlink" + (pathname === href ? " active" : "")}
      aria-current={pathname === href ? "page" : undefined}
      href={href}
    >
      <Icon size={17} strokeWidth={1.8} />
      <span>{label}</span>
      {href === "/review" && !!stats?.needs_review_count && (
        <span className="count">{stats.needs_review_count}</span>
      )}
    </Link>
  ));
  return (
    <div className="qx-shell">
      <aside className="qx-sidebar">
        <Link href="/" className="qx-brand" aria-label="Quick-XRay home">
          <Brand />
        </Link>
        <nav aria-label="Main navigation" className="qx-nav">
          {links}
        </nav>
        <div className="qx-sidebar-bottom">
          <div className="qx-status">
            <span
              className={
                "qx-dot " +
                (apiOnline === true
                  ? "online"
                  : apiOnline === false
                    ? "offline"
                    : "")
              }
            />
            {apiOnline === true
              ? "Local server connected"
              : apiOnline === false
                ? "Local server offline"
                : "Connecting"}
          </div>
          <div className="flex items-center gap-2">
            <ShieldCheck size={16} /> Private on this machine
          </div>
          {!!stats?.demo_count && (
            <button
              className="qx-btn quiet !justify-start !p-0"
              disabled={seeding}
              onClick={() => {
                if (
                  window.confirm(
                    "Remove sample receipts? Your own receipts will be kept.",
                  )
                )
                  void resetDemo();
              }}
            >
              <Trash2 size={15} /> Clear sample data
            </button>
          )}
        </div>
      </aside>
      <div className="qx-main">
        <header className="qx-topbar">
          <div className="qx-topbar-title">
            {nav.find((n) => n.href === pathname)?.label ?? "Workspace"}
          </div>
          <Link href="/" className="qx-mobile-brand">
            <Brand />
          </Link>
          <div className="qx-actions">
            <button
              className="qx-btn quiet"
              aria-label="Search workspace"
              onClick={() => setCommandOpen(true)}
            >
              <Search size={17} />
              <span className="qx-search-label">Search</span>
              <kbd className="qx-key">Ctrl K</kbd>
            </button>
            <button
              className="qx-btn primary"
              onClick={() => setUploadOpen(true)}
            >
              <Upload size={16} /> Import{" "}
              <span className="hidden sm:inline">receipts</span>
            </button>
          </div>
        </header>
        <nav className="qx-mobile-nav" aria-label="Mobile navigation">
          {links}
        </nav>
        <main className="qx-content">
          {error && (
            <div className="qx-alert">
              <span>Cannot reach the local ledger. {error}</span>
              <button className="qx-btn" onClick={() => void refresh()}>
                Retry
              </button>
            </div>
          )}
          {!!stats?.demo_count && (
            <div className="qx-alert info">
              <span>Showing sample data alongside any imported receipts.</span>
              <button
                className="qx-btn quiet !p-0"
                disabled={seeding}
                onClick={() => {
                  if (window.confirm("Remove sample receipts only?"))
                    void resetDemo();
                }}
              >
                Clear samples <ArrowUpRight size={13} />
              </button>
            </div>
          )}
          {children}
        </main>
      </div>
      <UploadDrawer />
      <CommandPalette />
    </div>
  );
}
