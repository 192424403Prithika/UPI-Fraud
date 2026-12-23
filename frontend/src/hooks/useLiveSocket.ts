import { useEffect, useRef, useState } from "react";
import type { LiveEvent } from "../types";

export type ConnectionStatus = "connecting" | "connected" | "reconnecting" | "disconnected";

export interface UseLiveSocketOptions {
  token: string | null;
  onEvent: (event: LiveEvent) => void;
  baseRetryMs?: number;
  maxRetryMs?: number;
}

export function useLiveSocket({
  token,
  onEvent,
  baseRetryMs = 500,
  maxRetryMs = 15000,
}: UseLiveSocketOptions) {
  const [status, setStatus] = useState<ConnectionStatus>("disconnected");
  const [retryCount, setRetryCount] = useState(0);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!token) {
      setStatus("disconnected");
      return;
    }

    let cancelled = false;
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;
    let attempt = 0;

    const connect = () => {
      if (cancelled) return;
      setStatus(attempt === 0 ? "connecting" : "reconnecting");

      const defaultRenderWs = "wss://upi-fraudwatch-api.onrender.com";
      const rawWsEnv = (import.meta.env.VITE_WS_URL || "").trim().replace(/\/+$/, "");
      const rawApiEnv = (import.meta.env.VITE_API_URL || "").trim().replace(/\/+$/, "");
      const isVercel = window.location.hostname.endsWith(".vercel.app");
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsBase = rawWsEnv
        ? rawWsEnv
        : rawApiEnv
        ? rawApiEnv.replace(/^http(s?):\/\//, "ws$1://")
        : isVercel
        ? defaultRenderWs
        : `${proto}//${window.location.host}`;
      const url = `${wsBase}/ws/live?token=${encodeURIComponent(token)}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        if (cancelled) return;
        attempt = 0;
        setRetryCount(0);
        setStatus("connected");
        pingTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data) as LiveEvent;
          if (parsed.type !== "pong") {
            onEventRef.current(parsed);
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (pingTimer) window.clearInterval(pingTimer);
        if (cancelled) return;
        attempt += 1;
        setRetryCount(attempt);
        const delay = Math.min(maxRetryMs, baseRetryMs * Math.pow(2, attempt - 1));
        setStatus("reconnecting");
        reconnectTimer = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      if (pingTimer) window.clearInterval(pingTimer);
      ws?.close();
      setStatus("disconnected");
    };
  }, [token, baseRetryMs, maxRetryMs]);

  return { status, retryCount };
}
