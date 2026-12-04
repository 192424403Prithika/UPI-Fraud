import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act } from "@testing-library/react";
import { RiskBadge } from "../components/RiskBadge";
import { LiveFeed } from "../components/LiveFeed";
import { useLiveSocket } from "../hooks/useLiveSocket";
import type { Transaction } from "../types";

const sampleTxn: Transaction = {
  id: 1,
  external_txn_id: "TXN-UI-9001",
  user_ref: "abc123",
  timestamp: "2025-05-01T02:00:00Z",
  amount_inr: 18500,
  lat: 28.61,
  lon: 77.2,
  region: "Delhi",
  distance_from_last_km: 1150,
  time_since_last_min: 30,
  speed_kmph: 2300,
  region_changed: true,
  hour: 2,
  time_bucket: "02",
  amount_bin: ">10",
  speed_bin: ">900",
  p_time: 0.19,
  p_amount: 0.31,
  p_location: 0.16,
  p_joint: 0.96,
  llr_time: 3.1,
  llr_amount: 3.8,
  llr_location: 2.9,
  risk_score: 96.0,
  risk_class: "Potentially Fraudulent",
  source: "simulator",
  label: null,
  latency_ms: 0.42,
  created_at: "2025-05-01T02:00:00Z",
};

describe("RiskBadge", () => {
  it("maps Normal, Suspicious, and Potentially Fraudulent with accessible labels", () => {
    const { rerender } = render(<RiskBadge riskClass="Normal" score={2.1} />);
    expect(screen.getByText("Normal")).toBeInTheDocument();

    rerender(<RiskBadge riskClass="Suspicious" score={18.5} />);
    expect(screen.getByText("Suspicious")).toBeInTheDocument();

    rerender(<RiskBadge riskClass="Potentially Fraudulent" score={96.0} />);
    expect(screen.getByText("Potentially Fraudulent")).toBeInTheDocument();
  });
});

describe("LiveFeed", () => {
  it("renders incoming transaction events", () => {
    render(<LiveFeed items={[sampleTxn]} />);
    expect(screen.getByText("TXN-UI-9001")).toBeInTheDocument();
    expect(screen.getByText(/18,500/)).toBeInTheDocument();
    expect(screen.getByText("Potentially Fraudulent")).toBeInTheDocument();
  });
});

describe("useLiveSocket", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("reconnects with backoff when WebSocket closes", () => {
    const instances: any[] = [];
    class MockWebSocket {
      static OPEN = 1;
      readyState = 1;
      onopen: (() => void) | null = null;
      onmessage: ((e: any) => void) | null = null;
      onclose: (() => void) | null = null;
      onerror: (() => void) | null = null;
      send = vi.fn();
      close = vi.fn();
      constructor(public url: string) {
        instances.push(this);
      }
    }
    vi.stubGlobal("WebSocket", MockWebSocket as any);

    function Harness() {
      const { status, retryCount } = useLiveSocket({
        token: "jwt-test",
        onEvent: () => {},
        baseRetryMs: 200,
      });
      return (
        <div>
          <span data-testid="status">{status}</span>
          <span data-testid="retries">{retryCount}</span>
        </div>
      );
    }

    render(<Harness />);
    expect(instances.length).toBe(1);

    act(() => {
      instances[0].onopen?.();
    });
    expect(screen.getByTestId("status").textContent).toBe("connected");

    act(() => {
      instances[0].onclose?.();
    });
    expect(screen.getByTestId("status").textContent).toBe("reconnecting");
    expect(screen.getByTestId("retries").textContent).toBe("1");

    act(() => {
      vi.advanceTimersByTime(250);
    });
    expect(instances.length).toBe(2);
  });
});
