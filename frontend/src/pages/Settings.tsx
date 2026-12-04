import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, RefreshCw, RotateCcw, Sparkles } from "lucide-react";
import { api } from "../api/client";

export const SettingsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [suspCutoff, setSuspCutoff] = useState(10);
  const [fraudCutoff, setFraudCutoff] = useState(30);
  const [binCutoff, setBinCutoff] = useState(0.3);

  const [simRate, setSimRate] = useState(10);
  const [simFraudRate, setSimFraudRate] = useState(0.025);

  const [newKeyName, setNewKeyName] = useState("");
  const [createdKeySecret, setCreatedKeySecret] = useState<string | null>(null);

  const [newUserEmail, setNewUserEmail] = useState("");
  const [newUserPwd, setNewUserPwd] = useState("");
  const [newUserRole, setNewUserRole] = useState<"admin" | "analyst" | "viewer">("analyst");
  const [notice, setNotice] = useState<string | null>(null);

  const { data: params } = useQuery({
    queryKey: ["model-params"],
    queryFn: () => api.getModelParams(),
  });
  const { data: simStatus } = useQuery({
    queryKey: ["sim-status"],
    queryFn: () => api.getSimulatorStatus(),
  });
  const { data: versions = [] } = useQuery({
    queryKey: ["model-versions"],
    queryFn: () => api.listVersions(),
  });
  const { data: apiKeys = [] } = useQuery({
    queryKey: ["api-keys"],
    queryFn: () => api.listApiKeys(),
  });
  const { data: users = [] } = useQuery({
    queryKey: ["users"],
    queryFn: () => api.listUsers(),
  });

  useEffect(() => {
    if (params?.thresholds) {
      setSuspCutoff(params.thresholds.suspicious_threshold);
      setFraudCutoff(params.thresholds.fraudulent_threshold);
      setBinCutoff(params.thresholds.binary_threshold);
    }
  }, [params]);

  useEffect(() => {
    if (simStatus) {
      setSimRate(simStatus.rate_per_sec);
      setSimFraudRate(simStatus.fraud_injection_rate);
    }
  }, [simStatus]);

  const saveThresholds = async () => {
    const res = await api.updateThresholds({
      suspicious_threshold: suspCutoff,
      fraudulent_threshold: fraudCutoff,
      binary_threshold: binCutoff,
    });
    setNotice(
      `Thresholds updated: Suspicious >= ${res.thresholds.suspicious_threshold}, Fraudulent >= ${res.thresholds.fraudulent_threshold}`
    );
    queryClient.invalidateQueries({ queryKey: ["model-params"] });
    queryClient.invalidateQueries({ queryKey: ["model-versions"] });
  };

  const handleSuggest = async () => {
    const s = await api.suggestThresholds();
    setSuspCutoff(s.suspicious_threshold);
    setFraudCutoff(s.fraudulent_threshold);
    setNotice(
      `Suggested thresholds from labelled data (F1=${s.best_f1}): Suspicious=${s.suspicious_threshold}, Fraudulent=${s.fraudulent_threshold}`
    );
  };

  const handleRebuild = async () => {
    const r = await api.rebuildModel();
    setNotice(`Model rebuilt (${r.version_tag}): ${r.totals.total} labelled records.`);
    queryClient.invalidateQueries({ queryKey: ["model-params"] });
    queryClient.invalidateQueries({ queryKey: ["model-versions"] });
  };

  const handleSimUpdate = async () => {
    await api.configureSimulator(simRate, simFraudRate);
    setNotice(
      `Simulator configured: ${simRate} tx/sec, fraud injection ${(simFraudRate * 100).toFixed(1)}%`
    );
    queryClient.invalidateQueries({ queryKey: ["sim-status"] });
  };

  const handleCreateKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKeyName.trim()) return;
    const res = await api.createApiKey(newKeyName.trim());
    setCreatedKeySecret(res.raw_key);
    setNewKeyName("");
    queryClient.invalidateQueries({ queryKey: ["api-keys"] });
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.createUser({ email: newUserEmail, password: newUserPwd, role: newUserRole });
    setNewUserEmail("");
    setNewUserPwd("");
    setNotice("User created.");
    queryClient.invalidateQueries({ queryKey: ["users"] });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-[#656D85] dark:text-slate-400">
          Make FraudWatch work for your rhythm — thresholds, simulator rate, API keys, and rollback
        </p>
      </div>

      {notice && (
        <div className="rounded-2xl border border-[#D4D6F5] bg-[#EAEBFA] px-4 py-2.5 text-xs text-[#212A4A] dark:border-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-200">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Thresholds */}
        <div className="daylight-card p-6 space-y-4">
          <h2 className="text-base font-semibold">Risk Classification Thresholds</h2>
          <div className="grid grid-cols-3 gap-3 text-xs">
            <div>
              <label className="block font-medium text-[#656D85]">Suspicious (&ge;)</label>
              <input
                type="number"
                value={suspCutoff}
                onChange={(e) => setSuspCutoff(Number(e.target.value))}
                className="mt-1 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block font-medium text-[#656D85]">Fraudulent (&ge;)</label>
              <input
                type="number"
                value={fraudCutoff}
                onChange={(e) => setFraudCutoff(Number(e.target.value))}
                className="mt-1 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block font-medium text-[#656D85]">Binary Prob</label>
              <input
                type="number"
                step={0.05}
                value={binCutoff}
                onChange={(e) => setBinCutoff(Number(e.target.value))}
                className="mt-1 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={saveThresholds}
              className="daylight-pill-btn bg-[#212A4A] text-[#FAF9F6] hover:bg-[#171E36]"
            >
              Save Thresholds
            </button>
            <button
              type="button"
              onClick={handleSuggest}
              className="daylight-pill-btn border border-[#E2DDD4] bg-[#F6F4EF] text-[#1D2642] hover:bg-[#EDE9DF] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>Suggest Thresholds</span>
            </button>
            <button
              type="button"
              onClick={handleRebuild}
              className="daylight-pill-btn border border-[#E2DDD4] bg-[#F6F4EF] text-[#1D2642] hover:bg-[#EDE9DF] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Rebuild Model</span>
            </button>
          </div>
        </div>

        {/* Simulator Controls */}
        <div className="daylight-card p-6 space-y-4">
          <h2 className="text-base font-semibold">Simulator Configuration</h2>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-medium text-[#656D85]">Rate (1–100 tx/sec)</label>
              <input
                type="number"
                min={1}
                max={100}
                value={simRate}
                onChange={(e) => setSimRate(Number(e.target.value))}
                className="mt-1 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block font-medium text-[#656D85]">Fraud Injection Rate (0–0.5)</label>
              <input
                type="number"
                min={0}
                max={0.5}
                step={0.005}
                value={simFraudRate}
                onChange={(e) => setSimFraudRate(Number(e.target.value))}
                className="mt-1 w-full rounded-2xl border border-[#E2DDD4] bg-[#F8F6F1] px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleSimUpdate}
              className="daylight-pill-btn bg-[#212A4A] text-[#FAF9F6] hover:bg-[#171E36]"
            >
              Apply Simulator Config
            </button>
            <button
              type="button"
              onClick={async () => {
                if (simStatus?.running) await api.stopSimulator();
                else await api.startSimulator();
                queryClient.invalidateQueries({ queryKey: ["sim-status"] });
              }}
              className="daylight-pill-btn bg-[#F6DF87] text-[#1D2642] hover:bg-[#EED36B]"
            >
              {simStatus?.running ? "Stop Simulator" : "Start Simulator"}
            </button>
          </div>
        </div>

        {/* API Keys */}
        <div className="daylight-card p-6 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-[#656D85]" /> Ingestion API Keys
          </h2>
          <form onSubmit={handleCreateKey} className="flex gap-2">
            <input
              type="text"
              placeholder="Key name (e.g. PSP Webhook)"
              value={newKeyName}
              onChange={(e) => setNewKeyName(e.target.value)}
              className="flex-1 rounded-full border border-[#E2DDD4] bg-[#F8F6F1] px-4 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
            <button type="submit" className="daylight-pill-btn bg-[#212A4A] px-4 py-1.5 text-white">
              Create Key
            </button>
          </form>
          {createdKeySecret && (
            <div className="rounded-2xl bg-[#FDF4D4] p-3 text-xs font-mono text-[#6F4D0B] dark:bg-amber-950/60 dark:text-amber-200">
              Copy now (shown once): {createdKeySecret}
            </div>
          )}
          <div className="space-y-2 text-xs">
            {apiKeys.map((k: any) => (
              <div key={k.id} className="flex items-center justify-between rounded-2xl bg-[#F6F4EF] px-3.5 py-2 dark:bg-slate-800">
                <span>
                  <strong>{k.name}</strong> ({k.key_prefix}…) — {k.is_active ? "Active" : "Revoked"}
                </span>
                {k.is_active && (
                  <button
                    type="button"
                    onClick={async () => {
                      await api.revokeApiKey(k.id);
                      queryClient.invalidateQueries({ queryKey: ["api-keys"] });
                    }}
                    className="font-semibold text-[#9F2E2B] hover:underline"
                  >
                    Revoke
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Users */}
        <div className="daylight-card p-6 space-y-3">
          <h2 className="text-base font-semibold">User Management</h2>
          <form onSubmit={handleCreateUser} className="grid grid-cols-3 gap-2 text-xs">
            <input
              type="email"
              required
              placeholder="Email"
              value={newUserEmail}
              onChange={(e) => setNewUserEmail(e.target.value)}
              className="rounded-full border border-[#E2DDD4] bg-[#F8F6F1] px-3 py-1.5 dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="password"
              required
              placeholder="Password"
              value={newUserPwd}
              onChange={(e) => setNewUserPwd(e.target.value)}
              className="rounded-full border border-[#E2DDD4] bg-[#F8F6F1] px-3 py-1.5 dark:border-slate-700 dark:bg-slate-800"
            />
            <div className="flex gap-1.5">
              <select
                value={newUserRole}
                onChange={(e) => setNewUserRole(e.target.value as any)}
                className="flex-1 rounded-full border border-[#E2DDD4] bg-[#F8F6F1] px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="analyst">analyst</option>
                <option value="viewer">viewer</option>
                <option value="admin">admin</option>
              </select>
              <button type="submit" className="daylight-pill-btn bg-[#212A4A] px-3.5 py-1.5 text-white">
                Add
              </button>
            </div>
          </form>
          <div className="space-y-2 text-xs">
            {users.map((u: any) => (
              <div key={u.id} className="flex justify-between rounded-2xl bg-[#F6F4EF] px-3.5 py-2 dark:bg-slate-800">
                <span>{u.email}</span>
                <span className="uppercase font-semibold text-[#5C647D]">{u.role}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Model Versions & Rollback */}
      <div className="daylight-card p-6">
        <h2 className="mb-3 text-base font-semibold">Model Version History &amp; Rollback</h2>
        <div className="space-y-2 text-xs">
          {versions.map((v: any) => (
            <div key={v.id} className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-[#F6F4EF] px-4 py-2.5 dark:bg-slate-800">
              <div>
                <span className="font-mono font-bold">{v.version_tag}</span> · {v.notes} ·{" "}
                <span className="text-[#656D85]">by {v.created_by}</span>
              </div>
              <button
                type="button"
                onClick={async () => {
                  const res = await api.rollbackVersion(v.id);
                  setNotice(`Rolled back to ${res.version_tag}`);
                  queryClient.invalidateQueries({ queryKey: ["model-params"] });
                }}
                className="inline-flex items-center gap-1 rounded-full border border-[#E2DDD4] bg-white px-3 py-1 font-medium hover:bg-[#EAEBFA] dark:border-slate-700 dark:bg-slate-700"
              >
                <RotateCcw className="h-3 w-3" />
                <span>Rollback</span>
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
