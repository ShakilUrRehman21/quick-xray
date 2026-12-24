import type { Metadata } from "next";
import { LedgerProvider } from "@/components/LedgerContext";
import { MotionShell } from "@/components/MotionShell";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "Quick-XRay — Your receipt ledger",
  description:
    "Private, local receipt intelligence for Blinkit, Zepto and Swiggy Instamart.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">
        <MotionShell>
          <LedgerProvider>
            <WorkspaceShell>{children}</WorkspaceShell>
          </LedgerProvider>
        </MotionShell>
      </body>
    </html>
  );
}
