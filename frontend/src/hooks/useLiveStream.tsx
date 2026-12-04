import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { useAuth } from "./useAuth";
import { type ConnectionStatus, useLiveSocket } from "./useLiveSocket";
import type { LiveEvent, MetricsSummary, Transaction } from "../types";

interface ToastAlert {
  id: string;
  title: string;
  detail: string;
  riskClass: string;
}

interface LiveStreamContextValue {
  connectionStatus: ConnectionStatus;
  retryCount: number;
  liveFeed: Transaction[];
  summary: MetricsSummary | null;
  openAlertsCount: number;
  toasts: ToastAlert[];
  soundEnabled: boolean;
  setSoundEnabled: (v: boolean) => void;
  dismissToast: (id: string) => void;
  refreshSummary: () => Promise<void>;
}

const LiveStreamContext = createContext<LiveStreamContextValue | null>(null);

function playAlertBeep() {
  try {
    const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = 880;
    gain.gain.value = 0.08;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.14);
  } catch {
    // Ignore audio errors if blocked by autoplay policy
  }
}

export const LiveStreamProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { token } = useAuth();
  const queryClient = useQueryClient();

  const [liveFeed, setLiveFeed] = useState<Transaction[]>([]);
  const [summary, setSummary] = useState<MetricsSummary | null>(null);
  const [openAlertsCount, setOpenAlertsCount] = useState<number>(0);
  const [toasts, setToasts] = useState<ToastAlert[]>([]);
  const [soundEnabled, setSoundEnabled] = useState<boolean>(false);
  const soundRef = useRef(soundEnabled);
  soundRef.current = soundEnabled;

  const refreshSummary = useCallback(async () => {
    if (!token) return;
    try {
      const data = await api.getSummary();
      setSummary(data);
      setOpenAlertsCount(data.open_alerts ?? 0);
    } catch {
      // ignore initial auth race
    }
  }, [token]);

  useEffect(() => {
    if (!token) {
      setLiveFeed([]);
      setSummary(null);
      setOpenAlertsCount(0);
      return;
    }
    refreshSummary();
    const timer = window.setInterval(refreshSummary, 5000);
    return () => window.clearInterval(timer);
  }, [token, refreshSummary]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const handleEvent = useCallback(
    (evt: LiveEvent) => {
      if (evt.type === "transaction_scored" && evt.data?.transaction) {
        const txn = evt.data.transaction as Transaction;
        setLiveFeed((prev) => [txn, ...prev].slice(0, 80));
        setSummary((prev) =>
          prev
            ? {
                ...prev,
                total_transactions: prev.total_transactions + 1,
                flagged_transactions:
                  txn.risk_class !== "Normal"
                    ? prev.flagged_transactions + 1
                    : prev.flagged_transactions,
              }
            : prev
        );
      } else if (evt.type === "alert_created" && evt.data) {
        setOpenAlertsCount((c) => c + 1);
        queryClient.invalidateQueries({ queryKey: ["alerts"] });
        if (evt.data.risk_class === "Potentially Fraudulent") {
          const toastId = `${evt.data.alert_id}-${Date.now()}`;
          setToasts((prev) =>
            [
              {
                id: toastId,
                title: `High-Risk Alert: ${evt.data.external_txn_id}`,
                detail: `Score ${Number(evt.data.risk_score).toFixed(1)} · ₹${Number(
                  evt.data.amount_inr
                ).toLocaleString("en-IN")}`,
                riskClass: evt.data.risk_class,
              },
              ...prev,
            ].slice(0, 4)
          );
          window.setTimeout(() => dismissToast(toastId), 5500);
          if (soundRef.current) playAlertBeep();
        }
      } else if (evt.type === "alert_reviewed" && evt.data) {
        if (typeof evt.data.open_count === "number") {
          setOpenAlertsCount(evt.data.open_count);
        }
        queryClient.invalidateQueries({ queryKey: ["alerts"] });
        queryClient.invalidateQueries({ queryKey: ["performance"] });
        queryClient.invalidateQueries({ queryKey: ["model-params"] });
      } else if (evt.type === "metrics_tick" && evt.data) {
        setSummary((prev) => (prev ? { ...prev, ...evt.data } : prev));
      }
    },
    [dismissToast, queryClient]
  );

  const { status: connectionStatus, retryCount } = useLiveSocket({
    token,
    onEvent: handleEvent,
  });

  return (
    <LiveStreamContext.Provider
      value={{
        connectionStatus,
        retryCount,
        liveFeed,
        summary,
        openAlertsCount,
        toasts,
        soundEnabled,
        setSoundEnabled,
        dismissToast,
        refreshSummary,
      }}
    >
      {children}
    </LiveStreamContext.Provider>
  );
};

export function useLiveStream(): LiveStreamContextValue {
  const ctx = useContext(LiveStreamContext);
  if (!ctx) throw new Error("useLiveStream must be used inside LiveStreamProvider");
  return ctx;
}
