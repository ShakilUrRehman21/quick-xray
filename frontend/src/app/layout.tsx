import type { Metadata } from "next";
import { LedgerProvider } from "@/components/LedgerContext";
import { MotionShell } from "@/components/MotionShell";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "QUICK-XRAY | 3D Quick-Commerce Invoice Telemetry",
  description:
    "Local-first 3D financial telemetry for Blinkit, Zepto, and Swiggy Instamart invoices.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-[#faf8f4] text-[#181615]">
        <MotionShell>
          <LedgerProvider>
            <WorkspaceShell>{children}</WorkspaceShell>
          </LedgerProvider>
        </MotionShell>
      </body>
    </html>
  );
}
