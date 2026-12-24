"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import {
  fetchInflationStats,
  fetchMonthlyFees,
  fetchMonthlySpend,
  fetchPlatformStats,
  fetchOverviewStats,
  resetDemoOrders,
  seedDemoOrders,
} from "@/lib/api";
import type {
  InflationItem,
  MonthlyFeeStat,
  MonthlySpend,
  OverviewStats,
  PlatformStat,
} from "@/lib/types";

interface LedgerContextValue {
  stats: OverviewStats | null;
  platforms: PlatformStat[];
  version: number;
  receiptQuery: string;
  setReceiptQuery: (query: string) => void;
  monthlyFees: MonthlyFeeStat[];
  monthlySpend: MonthlySpend[];
  inflationItems: InflationItem[];
  loading: boolean;
  seeding: boolean;
  apiOnline: boolean | null;
  error: string | null;
  uploadOpen: boolean;
  setUploadOpen: (open: boolean) => void;
  commandOpen: boolean;
  setCommandOpen: (open: boolean) => void;
  refresh: () => Promise<void>;
  seedDemo: () => Promise<void>;
  resetDemo: () => Promise<void>;
}

const LedgerContext = createContext<LedgerContextValue | null>(null);

export function LedgerProvider({ children }: { children: React.ReactNode }) {
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [platforms, setPlatforms] = useState<PlatformStat[]>([]);
  const [version, setVersion] = useState(0);
  const [receiptQuery, setReceiptQuery] = useState("");
  const [monthlySpend, setMonthlySpend] = useState<MonthlySpend[]>([]);
  const [monthlyFees, setMonthlyFees] = useState<MonthlyFeeStat[]>([]);
  const [inflationItems, setInflationItems] = useState<InflationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [overviewData, platformData, feesData, inflationData, spendData] =
        await Promise.all([
          fetchOverviewStats(),
          fetchPlatformStats(),
          fetchMonthlyFees(),
          fetchInflationStats(),
          fetchMonthlySpend(),
        ]);
      setStats(overviewData);
      setPlatforms(platformData);
      setVersion((v) => v + 1);
      setMonthlyFees(feesData);
      setInflationItems(inflationData);
      setMonthlySpend(spendData);
      setApiOnline(true);
      setError(null);
    } catch (err) {
      setApiOnline(false);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to backend API."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    void Promise.all([
      fetchOverviewStats(),
      fetchPlatformStats(),
      fetchMonthlyFees(),
      fetchInflationStats(),
      fetchMonthlySpend(),
    ])
      .then(([overviewData, platformData, feesData, inflationData, spendData]) => {
        if (!active) return;
        setStats(overviewData);
        setPlatforms(platformData);
        setVersion((v) => v + 1);
        setMonthlyFees(feesData);
        setInflationItems(inflationData);
      setMonthlySpend(spendData);
        setApiOnline(true);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setApiOnline(false);
        setError(
          err instanceof Error
            ? err.message
            : "Unable to connect to backend API."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
      }
      if (e.key === "Escape") {
        setCommandOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const seedDemo = useCallback(async () => {
    setSeeding(true);
    try {
      await seedDemoOrders();
      await refresh();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load sample ledger."
      );
    } finally {
      setSeeding(false);
    }
  }, [refresh]);

  const resetDemo = useCallback(async () => {
    setSeeding(true);
    try {
      await resetDemoOrders();
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear sample receipts.");
    } finally {
      setSeeding(false);
    }
  }, [refresh]);

  return (
    <LedgerContext.Provider
      value={{
        stats,
        platforms,
        version,
        receiptQuery,
        setReceiptQuery,
        monthlyFees,
        monthlySpend,
        inflationItems,
        loading,
        seeding,
        apiOnline,
        error,
        uploadOpen,
        setUploadOpen,
        commandOpen,
        setCommandOpen,
        refresh,
        seedDemo,
        resetDemo,
      }}
    >
      {children}
    </LedgerContext.Provider>
  );
}

export function useLedger(): LedgerContextValue {
  const ctx = useContext(LedgerContext);
  if (!ctx) {
    throw new Error("useLedger must be used inside LedgerProvider");
  }
  return ctx;
}
