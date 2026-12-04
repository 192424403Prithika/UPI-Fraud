export type Role = "admin" | "analyst" | "viewer";

export type RiskClass = "Normal" | "Suspicious" | "Potentially Fraudulent";

export interface User {
  id: number;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface Transaction {
  id: number;
  external_txn_id: string;
  user_ref: string;
  timestamp: string;
  amount_inr: number;
  lat: number | null;
  lon: number | null;
  region: string;
  distance_from_last_km: number;
  time_since_last_min: number;
  speed_kmph: number;
  region_changed: boolean;
  hour: number;
  time_bucket: string;
  amount_bin: string;
  speed_bin: string;
  p_time: number;
  p_amount: number;
  p_location: number;
  p_joint: number;
  llr_time: number;
  llr_amount: number;
  llr_location: number;
  risk_score: number;
  risk_class: RiskClass;
  source: string;
  label: number | null;
  latency_ms: number;
  created_at: string;
}

export interface BayesExplanation {
  prior_fraud: number;
  p_time: number;
  p_amount: number;
  p_location: number;
  p_joint: number;
  llr_time: number;
  llr_amount: number;
  llr_location: number;
  llr_total: number;
  time_bucket: string;
  amount_bin: string;
  speed_bin: string;
  region_changed: boolean;
}

export interface AlertItem {
  id: number;
  transaction_id: number;
  status: "open" | "confirmed_fraud" | "false_alarm";
  reviewed_by: string | null;
  reviewed_at: string | null;
  notes: string | null;
  created_at: string;
  transaction?: Transaction | null;
}

export interface MetricsSummary {
  total_transactions: number;
  flagged_transactions: number;
  open_alerts: number;
  avg_risk_score: number;
  labelled_total: number;
  labelled_fraud: number;
  fraud_rate_pct: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  txns_per_min: number;
  simulator_running: boolean;
}

export interface LiveEvent {
  type: "transaction_scored" | "alert_created" | "alert_reviewed" | "metrics_tick" | "pong";
  data: any;
}
