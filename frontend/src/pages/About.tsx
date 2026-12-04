import React from "react";

export const AboutPage: React.FC = () => {
  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <div className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#8E94A6]">
          TRANSPARENT METHODOLOGY
        </div>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight">About UPI FraudWatch</h1>
        <p className="mt-1 text-sm text-[#656D85] dark:text-slate-400">
          A Conditional Probability Approach to Identifying Fraudulent UPI Transactions Based on Transaction Time, Amount and Location Patterns
        </p>
      </div>

      <section className="rounded-3xl border border-[#F2E09B] bg-[#FDF4D4] p-6 text-sm text-[#6F4D0B] shadow-daylight dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
        <h2 className="font-bold">Honest Data &amp; Privacy Notice</h2>
        <p className="mt-1.5 leading-relaxed">
          There is no public live UPI transaction feed. UPI FraudWatch is architected to ingest
          real transactions from any authorized bank or PSP webhook, Kafka stream, or file export
          using HMAC-hashed user identifiers (never storing raw names, phone numbers, or VPAs). For
          development and demonstration, it ships with a synthetic 100,000-row seed dataset and an
          in-app transaction simulator clearly labelled &ldquo;Simulated data&rdquo;.
        </p>
      </section>

      <section className="daylight-card p-6 space-y-3 text-sm">
        <h2 className="text-base font-bold">Bayesian Probability Engine</h2>
        <p className="text-[#5C647D] dark:text-slate-300">
          Every transaction is discretized into three interpretable behavioral signals:
          <strong> Time</strong> (hour 0–23, highlighting late-night 00:00–05:00),
          <strong> Amount</strong> (6 INR-thousand bins), and
          <strong> Location / Travel Speed</strong> (&lt;100, 100–300, 300–900, &gt;900 km/h).
        </p>
        <ul className="list-disc pl-5 space-y-1.5 font-mono text-xs bg-[#F6F4EF] p-4 rounded-2xl dark:bg-slate-800">
          <li>Priors: P(F) = n(F) / n(S),  P(N) = 1 - P(F)</li>
          <li>Laplace Likelihood: P(X=b | C) = (count(X=b, C) + alpha) / (count(C) + alpha * K)</li>
          <li>Total Probability: P(B) = P(B|F)P(F) + P(B|N)P(N)</li>
          <li>Single-Feature Bayes: P(F | B) = P(B|F)P(F) / P(B)</li>
          <li>Combined Posterior: P(F | T,A,L) = P(T|F)P(A|F)P(L|F)P(F) / [ P(T|F)P(A|F)P(L|F)P(F) + P(T|N)P(A|N)P(L|N)P(N) ]</li>
        </ul>
      </section>

      <section className="daylight-card p-6 space-y-2 text-sm">
        <h2 className="text-base font-bold">Key Assumptions &amp; Limitations</h2>
        <ul className="list-disc pl-5 space-y-1.5 text-[#5C647D] dark:text-slate-300">
          <li>
            <strong>Conditional Independence (Naive Bayes):</strong> Assumes Time, Amount, and
            Travel Speed are independent given Fraud/Normal, which may under- or over-estimate
            correlated bursts.
          </li>
          <li>
            <strong>Severe Class Imbalance (~1.05% Fraud):</strong> Raw accuracy is misleading;
            precision, recall, F1, and PR-AUC drive operational threshold choices.
          </li>
          <li>
            <strong>Discretization:</strong> Binning continuous INR amounts and speeds improves
            interpretability and speed (&lt;1 ms) at the cost of sharp bin boundaries.
          </li>
          <li>
            <strong>Business Cost Trade-Off:</strong> Thresholds depend on false-alarm customer
            friction versus missed-fraud loss.
          </li>
        </ul>
      </section>
    </div>
  );
};
