"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowUpRight, CheckCircle2, ChevronDown, Play, RefreshCw, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  analyzePayload,
  fetchHealth,
  fetchMerchants,
  fetchRecentScans,
  fetchThreats,
  registerMerchant,
  reportThreat,
} from "@/lib/api";
import type {
  AnalyzeResponse,
  HealthResponse,
  MerchantRecord,
  ScanHistoryItem,
  ThreatIndicatorRecord,
} from "@/lib/types";

export default function ShopRegistryPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [merchants, setMerchants] = useState<MerchantRecord[]>([]);
  const [scans, setScans] = useState<ScanHistoryItem[]>([]);
  const [threats, setThreats] = useState<ThreatIndicatorRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Shop registration state (clean empty defaults)
  const [merchantTag, setMerchantTag] = useState("");
  const [businessName, setBusinessName] = useState("");
  const [verifiedVpa, setVerifiedVpa] = useState("");
  const [mcc, setMcc] = useState("");
  const [city, setCity] = useState("");
  const [merchantMsg, setMerchantMsg] = useState<string | null>(null);

  // Scam reporting state (clean empty defaults)
  const [indicatorType, setIndicatorType] = useState<"vpa" | "domain" | "url">("vpa");
  const [indicatorValue, setIndicatorValue] = useState("");
  const [threatCategory, setThreatCategory] = useState("refund_scam");
  const [threatNotes, setThreatNotes] = useState("");
  const [threatMsg, setThreatMsg] = useState<string | null>(null);

  // Developer API Tester state (clean empty defaults)
  const [sandboxPayload, setSandboxPayload] = useState("");
  const [sandboxContext, setSandboxContext] = useState("");
  const [sandboxJson, setSandboxJson] = useState<AnalyzeResponse | null>(null);
  const [sandboxLoading, setSandboxLoading] = useState(false);

  const loadConsoleData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, m, s, t] = await Promise.all([
        fetchHealth(),
        fetchMerchants(),
        fetchRecentScans(15),
        fetchThreats(),
      ]);
      setHealth(h);
      setMerchants(m);
      setScans(s);
      setThreats(t);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to connect to the UpiSentry service."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadConsoleData();
  }, [loadConsoleData]);

  const avgLatency = useMemo(() => {
    if (scans.length === 0) return "—";
    const sum = scans.reduce((acc, item) => acc + item.latency_ms, 0);
    return `${(sum / scans.length).toFixed(0)} ms`;
  }, [scans]);

  const handleRegisterMerchant = async (e: React.FormEvent) => {
    e.preventDefault();
    setMerchantMsg(null);
    try {
      const created = await registerMerchant({
        merchant_tag: merchantTag.trim(),
        business_name: businessName.trim(),
        verified_vpa: verifiedVpa.trim(),
        mcc: mcc.trim() || "5499",
        city: city.trim(),
      });
      setMerchantMsg(`Saved official QR for '${created.business_name}'.`);
      setMerchantTag("");
      setBusinessName("");
      setVerifiedVpa("");
      setMcc("");
      setCity("");
      await loadConsoleData();
    } catch (err) {
      setMerchantMsg(
        err instanceof Error ? `Error: ${err.message}` : "Could not save shop."
      );
    }
  };

  const handleReportThreat = async (e: React.FormEvent) => {
    e.preventDefault();
    setThreatMsg(null);
    try {
      const created = await reportThreat({
        indicator_type: indicatorType,
        indicator_value: indicatorValue.trim(),
        category: threatCategory,
        notes: threatNotes.trim() || "Reported via Shop Registry",
      });
      setThreatMsg(`Reported ${created.indicator_value} — now blocked for all users.`);
      setIndicatorValue("");
      setThreatNotes("");
      await loadConsoleData();
    } catch (err) {
      setThreatMsg(
        err instanceof Error ? `Error: ${err.message}` : "Could not save report."
      );
    }
  };

  const runSandboxRequest = async () => {
    if (!sandboxPayload.trim()) return;
    setSandboxLoading(true);
    setError(null);
    try {
      const res = await analyzePayload({
        payload: sandboxPayload.trim(),
        context_text: sandboxContext.trim() || null,
        check_live_url: false,
      });
      setSandboxJson(res);
      await loadConsoleData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Test call failed.");
    } finally {
      setSandboxLoading(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-[1360px] w-full mx-auto px-4 sm:px-6 py-6 sm:py-8 flex flex-col gap-8">
        {/* Title + Summary Cards */}
        <section className="flex flex-col gap-5">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
            <div>
              <span className="font-mono text-xs text-light-primary uppercase font-semibold">
                SHOP PROTECTION &amp; COMMUNITY REPORTS
              </span>
              <h1 className="font-headline text-2xl sm:text-3xl font-bold text-light-on-surface">
                Verified Shop List &amp; Scam Reports
              </h1>
            </div>
            <button
              type="button"
              onClick={() => void loadConsoleData()}
              className="inline-flex items-center gap-1.5 self-start sm:self-auto px-3 py-1.5 rounded border border-light-outline bg-light-surface-card text-light-on-surface font-headline text-xs font-semibold hover:bg-light-surface-low cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
              <span>Refresh</span>
            </button>
          </div>

          {error && (
            <div className="bg-verdict-red-bg text-verdict-red-text border border-verdict-red rounded p-3.5 flex items-center gap-2.5 text-sm">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <div className="obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded-md p-4 flex flex-col gap-1">
              <span className="font-mono text-[11px] text-dark-on-surface-muted uppercase">
                VERIFIED SHOPS
              </span>
              <span className="font-mono text-2xl font-semibold text-dark-on-surface tabular-nums">
                {health?.merchants_count ?? "—"}
              </span>
            </div>
            <div className="obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded-md p-4 flex flex-col gap-1">
              <span className="font-mono text-[11px] text-dark-on-surface-muted uppercase">
                REPORTED SCAMS
              </span>
              <span className="font-mono text-2xl font-semibold text-dark-primary tabular-nums">
                {health?.threats_count ?? "—"}
              </span>
            </div>
            <div className="obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded-md p-4 flex flex-col gap-1">
              <span className="font-mono text-[11px] text-dark-on-surface-muted uppercase">
                AVERAGE CHECK SPEED
              </span>
              <span className="font-mono text-2xl font-semibold text-dark-on-surface tabular-nums">
                {avgLatency}
              </span>
            </div>
            <div className="obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded-md p-4 flex flex-col gap-1">
              <span className="font-mono text-[11px] text-dark-on-surface-muted uppercase">
                TOTAL CHECKS RUN
              </span>
              <span className="font-mono text-2xl font-semibold text-dark-on-surface tabular-nums">
                {health?.recent_scans_count ?? "—"}
              </span>
            </div>
          </div>
        </section>

        {/* Main Two-Column Section */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-start">
          {/* Left: Verified Shops + Register Shop */}
          <section className="lg:col-span-6 flex flex-col gap-6">
            <div className="bg-light-surface-card border border-light-outline rounded-md overflow-hidden">
              <div className="px-5 py-3.5 border-b border-light-outline flex items-center justify-between">
                <h2 className="font-headline text-base font-bold text-light-on-surface">
                  Verified Shops (Protects Against Fake Stickers)
                </h2>
              </div>

              {merchants.length === 0 ? (
                <div className="px-5 py-6 text-center font-body text-xs text-light-on-surface-muted">
                  No shops registered yet. Register your shop&apos;s official UPI ID below.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead className="bg-light-surface-low border-b border-light-outline">
                      <tr>
                        <th className="px-4 py-2.5 font-headline text-xs font-semibold text-light-on-surface-muted">
                          Shop Name
                        </th>
                        <th className="px-4 py-2.5 font-headline text-xs font-semibold text-light-on-surface-muted">
                          City
                        </th>
                        <th className="px-4 py-2.5 font-headline text-xs font-semibold text-light-on-surface-muted">
                          Official UPI ID
                        </th>
                        <th className="px-4 py-2.5 font-headline text-xs font-semibold text-light-on-surface-muted">
                          Status
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-light-outline">
                      {merchants.map((m) => (
                        <tr key={m.merchant_tag} className="hover:bg-light-surface/60">
                          <td className="px-4 py-2.5 font-body text-xs font-medium text-light-on-surface">
                            {m.business_name}
                          </td>
                          <td className="px-4 py-2.5 font-body text-xs text-light-on-surface-muted">
                            {m.city || "—"}
                          </td>
                          <td className="px-4 py-2.5 font-mono text-xs text-light-on-surface-muted">
                            {m.verified_vpa}
                          </td>
                          <td className="px-4 py-2.5">
                            <span className="inline-flex px-2 py-0.5 rounded bg-verdict-green-bg text-verdict-green-text font-mono text-[11px] font-semibold">
                              VERIFIED
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Register Shop Form */}
            <form
              onSubmit={handleRegisterMerchant}
              className="bg-light-surface-card border border-light-outline rounded-md p-5 flex flex-col gap-4"
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-headline text-base font-bold text-light-on-surface">
                  Register a Shop&apos;s Official QR
                </h3>
                <Link
                  href="/scan"
                  className="inline-flex items-center gap-1 font-headline text-xs font-semibold text-light-primary hover:underline"
                >
                  <span>Check a Shop QR</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <label className="flex flex-col gap-1">
                  <span className="font-headline text-xs font-semibold text-light-on-surface">
                    Short Shop Code
                  </span>
                  <input
                    required
                    pattern="[a-zA-Z0-9_-]+"
                    value={merchantTag}
                    onChange={(e) => setMerchantTag(e.target.value)}
                    placeholder="e.g. my-shop-01"
                    className="rounded border border-light-outline bg-light-surface px-3 py-2 font-mono text-xs text-light-on-surface"
                  />
                </label>
                <label className="flex flex-col gap-1">
                  <span className="font-headline text-xs font-semibold text-light-on-surface">
                    Shop Name
                  </span>
                  <input
                    required
                    value={businessName}
                    onChange={(e) => setBusinessName(e.target.value)}
                    placeholder="Enter shop name"
                    className="rounded border border-light-outline bg-light-surface px-3 py-2 font-body text-xs text-light-on-surface"
                  />
                </label>
                <label className="flex flex-col gap-1">
                  <span className="font-headline text-xs font-semibold text-light-on-surface">
                    Shop&apos;s Official UPI ID
                  </span>
                  <input
                    required
                    value={verifiedVpa}
                    onChange={(e) => setVerifiedVpa(e.target.value)}
                    placeholder="shop@bank"
                    className="rounded border border-light-outline bg-light-surface px-3 py-2 font-mono text-xs text-light-on-surface"
                  />
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <label className="flex flex-col gap-1">
                    <span className="font-headline text-xs font-semibold text-light-on-surface">
                      Category Code
                    </span>
                    <input
                      pattern="\d{4}"
                      value={mcc}
                      onChange={(e) => setMcc(e.target.value)}
                      placeholder="5499"
                      className="rounded border border-light-outline bg-light-surface px-3 py-2 font-mono text-xs text-light-on-surface"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-headline text-xs font-semibold text-light-on-surface">
                      City
                    </span>
                    <input
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      placeholder="Optional"
                      className="rounded border border-light-outline bg-light-surface px-3 py-2 font-body text-xs text-light-on-surface"
                    />
                  </label>
                </div>
              </div>

              {merchantMsg && (
                <div className="flex items-center gap-2 font-body text-xs text-verdict-green-text bg-verdict-green-bg border border-verdict-green rounded px-3 py-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>{merchantMsg}</span>
                </div>
              )}

              <div className="flex justify-end">
                <button
                  type="submit"
                  className="inline-flex items-center justify-center bg-light-primary text-white px-5 py-2 rounded border border-light-primary font-headline text-xs font-semibold hover:bg-accent transition-colors cursor-pointer"
                >
                  Save Official Shop QR
                </button>
              </div>
            </form>

            {/* Reported Scams List */}
            <div className="bg-light-surface-card border border-light-outline rounded-md overflow-hidden">
              <div className="px-5 py-3.5 border-b border-light-outline flex items-center justify-between">
                <h2 className="font-headline text-base font-bold text-light-on-surface">
                  Reported Scam UPI IDs &amp; Fake Websites
                </h2>
                <span className="font-mono text-[11px] text-light-on-surface-muted">
                  {threats.length} BLOCKED
                </span>
              </div>
              {threats.length === 0 ? (
                <div className="px-5 py-6 text-center font-body text-xs text-light-on-surface-muted">
                  No user-reported IDs yet. Built-in fraud and fake bank detection rules are active.
                </div>
              ) : (
                <div className="max-h-56 overflow-y-auto divide-y divide-light-outline">
                  {threats.map((t) => (
                    <div
                      key={t.id}
                      className="px-4 py-2.5 flex items-center justify-between gap-3"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="font-mono text-[10px] uppercase px-1.5 py-0.5 rounded bg-verdict-red-bg text-verdict-red-text font-semibold shrink-0">
                          {t.indicator_type === "vpa" ? "UPI ID" : t.indicator_type}
                        </span>
                        <span className="font-mono text-xs text-light-on-surface truncate">
                          {t.indicator_value}
                        </span>
                      </div>
                      <span className="font-body text-xs text-light-on-surface-muted shrink-0">
                        {t.category.replace(/_/g, " ")}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>

          {/* Right: Recent Safety Checks + Report Scam + Optional Tech Inspector */}
          <section className="lg:col-span-6 flex flex-col gap-6">
            {/* Recent Checks */}
            <div className="bg-light-surface-card border border-light-outline rounded-md overflow-hidden">
              <div className="px-5 py-3.5 border-b border-light-outline flex items-center justify-between">
                <h2 className="font-headline text-base font-bold text-light-on-surface">
                  Recent Safety Checks
                </h2>
                <span className="font-mono text-[11px] text-accent font-semibold">
                  LIVE
                </span>
              </div>
              <div className="divide-y divide-light-outline max-h-64 overflow-y-auto">
                {scans.length === 0 ? (
                  <div className="px-5 py-6 text-center font-body text-xs text-light-on-surface-muted">
                    No checks run yet. Check a QR code or link in &ldquo;Check QR / Link&rdquo;.
                  </div>
                ) : (
                  scans.map((item) => {
                    const badgeClass =
                      item.verdict === "RED"
                        ? "bg-verdict-red-bg text-verdict-red-text"
                        : item.verdict === "AMBER"
                        ? "bg-verdict-amber-bg text-verdict-amber-text"
                        : "bg-verdict-green-bg text-verdict-green-text";
                    const verdictWord =
                      item.verdict === "RED"
                        ? "DANGER"
                        : item.verdict === "AMBER"
                        ? "CAUTION"
                        : "SAFE";

                    return (
                      <div
                        key={item.request_id}
                        className="px-5 py-3 flex items-center justify-between gap-3"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <span
                            className={`px-2 py-0.5 rounded font-mono text-[11px] font-semibold shrink-0 ${badgeClass}`}
                          >
                            {verdictWord}
                          </span>
                          <span className="font-mono text-xs text-light-on-surface truncate">
                            {item.payload_preview}
                          </span>
                        </div>
                        <span className="font-mono text-xs text-light-on-surface-muted tabular-nums shrink-0">
                          {Math.max(1, Math.round(item.latency_ms))}ms
                        </span>
                      </div>
                    );
                  })
                )}
              </div>
            </div>

            {/* Report Scam Form */}
            <form
              onSubmit={handleReportThreat}
              className="bg-light-surface-card border border-light-outline rounded-md p-5 flex flex-col gap-4"
            >
              <h3 className="font-headline text-base font-bold text-light-on-surface">
                Report a Scam UPI ID or Fake Website
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <label className="flex flex-col gap-1">
                  <span className="font-headline text-xs font-semibold text-light-on-surface">
                    What to Report
                  </span>
                  <select
                    value={indicatorType}
                    onChange={(e) =>
                      setIndicatorType(e.target.value as "vpa" | "domain" | "url")
                    }
                    className="rounded border border-light-outline bg-light-surface px-3 py-2 font-body text-xs text-light-on-surface"
                  >
                    <option value="vpa">UPI ID</option>
                    <option value="domain">Website Domain</option>
                    <option value="url">Full Link</option>
                  </select>
                </label>

                <label className="flex flex-col gap-1 sm:col-span-2">
                  <span className="font-headline text-xs font-semibold text-light-on-surface">
                    Suspicious UPI ID or Website
                  </span>
                  <input
                    required
                    value={indicatorValue}
                    onChange={(e) => setIndicatorValue(e.target.value)}
                    placeholder={
                      indicatorType === "vpa"
                        ? "Enter scammer UPI ID"
                        : "Enter fake website"
                    }
                    className="rounded border border-light-outline bg-light-surface px-3 py-2 font-mono text-xs text-light-on-surface"
                  />
                </label>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="flex flex-col gap-1">
                  <span className="font-headline text-xs font-semibold text-light-on-surface">
                    Type of Scam
                  </span>
                  <select
                    value={threatCategory}
                    onChange={(e) => setThreatCategory(e.target.value)}
                    className="rounded border border-light-outline bg-light-surface px-3 py-2 font-body text-xs text-light-on-surface"
                  >
                    <option value="refund_scam">Fake Refund / Cashback</option>
                    <option value="qr_swap">Swapped Shop QR Sticker</option>
                    <option value="kyc_phishing">Fake Bank KYC Link</option>
                    <option value="utility_scam">Electricity Bill Threat</option>
                  </select>
                </label>
                <label className="flex flex-col gap-1">
                  <span className="font-headline text-xs font-semibold text-light-on-surface">
                    Details (Optional)
                  </span>
                  <input
                    value={threatNotes}
                    onChange={(e) => setThreatNotes(e.target.value)}
                    placeholder="What happened?"
                    className="rounded border border-light-outline bg-light-surface px-3 py-2 font-body text-xs text-light-on-surface"
                  />
                </label>
              </div>

              {threatMsg && (
                <div className="flex items-center gap-2 font-body text-xs text-verdict-green-text bg-verdict-green-bg border border-verdict-green rounded px-3 py-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  <span>{threatMsg}</span>
                </div>
              )}

              <div className="flex justify-end">
                <button
                  type="submit"
                  className="inline-flex items-center justify-center bg-light-surface text-light-on-surface px-5 py-2 rounded border border-light-outline font-headline text-xs font-semibold hover:bg-light-surface-low transition-colors cursor-pointer"
                >
                  Submit Scam Report
                </button>
              </div>
            </form>

            {/* Collapsible Developer/Bank API Tester */}
            <details className="obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded-md overflow-hidden">
              <summary className="px-5 py-3.5 flex items-center justify-between cursor-pointer select-none">
                <span className="font-headline text-xs font-semibold text-dark-on-surface">
                  For Banks &amp; Developers: Test Raw Risk API (POST /v1/analyze)
                </span>
                <ChevronDown className="w-4 h-4 text-dark-on-surface-muted" />
              </summary>

              <div className="p-4 border-t border-dark-outline flex flex-col gap-3">
                <div className="flex justify-end">
                  <button
                    type="button"
                    disabled={sandboxLoading || !sandboxPayload.trim()}
                    onClick={() => void runSandboxRequest()}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-accent text-white font-headline text-xs font-semibold hover:opacity-95 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    <Play className="w-3 h-3" />
                    <span>{sandboxLoading ? "Calling..." : "Run Live API Call"}</span>
                  </button>
                </div>

                <input
                  type="text"
                  value={sandboxPayload}
                  onChange={(e) => setSandboxPayload(e.target.value)}
                  placeholder="Enter upi://... or https://... payload"
                  className="w-full rounded border border-dark-outline bg-dark-surface-low px-3 py-1.5 font-mono text-xs text-dark-on-surface"
                  aria-label="API payload"
                />
                <input
                  type="text"
                  value={sandboxContext}
                  onChange={(e) => setSandboxContext(e.target.value)}
                  placeholder="Optional accompanying message context"
                  className="w-full rounded border border-dark-outline bg-dark-surface-low px-3 py-1.5 font-body text-xs text-dark-on-surface-muted"
                  aria-label="API context"
                />

                <pre className="p-3 rounded bg-dark-surface-low border border-dark-outline font-mono text-[11px] text-dark-on-surface overflow-x-auto max-h-64 leading-relaxed">
                  {sandboxJson
                    ? JSON.stringify(
                        {
                          request_id: sandboxJson.request_id,
                          verdict: sandboxJson.verdict,
                          risk_score: sandboxJson.risk_score,
                          latency_ms: sandboxJson.latency_ms,
                          safe_handoff_allowed: sandboxJson.safe_handoff_allowed,
                          money_card: sandboxJson.money_card,
                          contradiction: sandboxJson.contradiction,
                        },
                        null,
                        2
                      )
                    : 'Enter a payload and click "Run Live API Call" to inspect the JSON response.'}
                </pre>
              </div>
            </details>
          </section>
        </div>
      </div>
    </AppShell>
  );
}
