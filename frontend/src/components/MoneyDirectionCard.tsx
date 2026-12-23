"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowDown,
  ArrowRight,
  Ban,
  CheckCircle2,
  ExternalLink,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Store,
} from "lucide-react";
import type { AnalyzeResponse } from "@/lib/types";

interface MoneyDirectionCardProps {
  result: AnalyzeResponse;
}

export function MoneyDirectionCard({ result }: MoneyDirectionCardProps) {
  const [amberConfirmed, setAmberConfirmed] = useState(false);

  const isRed = result.verdict === "RED";
  const isAmber = result.verdict === "AMBER";
  const isGreen = result.verdict === "GREEN";

  const bannerStyles = isRed
    ? "bg-verdict-red text-white border-verdict-red"
    : isAmber
    ? "bg-verdict-amber text-white border-verdict-amber"
    : "bg-verdict-green text-white border-verdict-green";

  const verdictLabel = isRed
    ? result.payload_type === "plain_text"
      ? "DANGER — FAKE OR UNSAFE QR"
      : "DANGER — DO NOT PAY"
    : isAmber
    ? result.payload_type === "plain_text"
      ? "CAUTION — NOT A UPI PAYMENT QR"
      : "BE CAREFUL — DOUBLE CHECK"
    : result.merchant_check.status === "verified_match"
    ? "SAFE — VERIFIED SHOP"
    : result.url_trace
    ? "SAFE — OFFICIAL WEBSITE"
    : result.upi_details
    ? "SAFE — VERIFIED MERCHANT QR"
    : "NO THREATS FOUND";

  const amountBadgeText =
    result.money_card.direction === "EXTERNAL_WEB_LINK"
      ? "OPENS WEBSITE"
      : result.money_card.direction === "INFO_ONLY"
      ? "TEXT ONLY"
      : result.money_card.amount_inr !== null
      ? `₹${result.money_card.amount_inr.toLocaleString("en-IN")} GOES OUT`
      : "MONEY GOES OUT";

  const directionTagLabel =
    result.money_card.direction === "EXTERNAL_WEB_LINK"
      ? "WEBSITE LINK"
      : result.money_card.direction === "RECURRING_MANDATE"
      ? "AUTO-DEDUCT REQUEST"
      : result.money_card.direction === "INFO_ONLY"
      ? "PLAIN TEXT"
      : "MONEY LEAVES YOUR BANK";

  const amountBadgeColor = isRed
    ? "bg-verdict-red text-white"
    : isAmber
    ? "bg-verdict-amber text-white"
    : "bg-verdict-green text-white";

  const canLaunchUpi =
    Boolean(result.handoff_uri) &&
    result.safe_handoff_allowed &&
    (isGreen || (isAmber && amberConfirmed));

  return (
    <motion.div
      key={result.request_id}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, ease: [0.2, 0, 0, 1] }}
      className="flex flex-col gap-5"
    >
      {/* Prominent Verdict Banner */}
      <div
        className={`rounded-md border p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${bannerStyles}`}
      >
        <div className="flex items-center gap-3">
          {isRed ? (
            <ShieldAlert className="w-8 h-8 shrink-0" aria-hidden="true" />
          ) : isAmber ? (
            <AlertTriangle className="w-8 h-8 shrink-0" aria-hidden="true" />
          ) : (
            <ShieldCheck className="w-8 h-8 shrink-0" aria-hidden="true" />
          )}
          <div className="flex flex-col">
            <span className="font-mono text-[11px] uppercase tracking-wider opacity-90">
              SAFETY RESULT • CHECKED IN {Math.max(1, Math.round(result.latency_ms))}ms
            </span>
            <h2 className="font-headline text-xl sm:text-2xl font-bold leading-tight">
              {verdictLabel}
            </h2>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="flex flex-col sm:items-end">
            <span className="font-mono text-[11px] uppercase opacity-90">DANGER LEVEL</span>
            <span className="font-mono text-lg font-semibold tabular-nums">
              {result.risk_score}/100
            </span>
          </div>
        </div>
      </div>

      {/* Who Pays Whom Card */}
      <div className="bg-light-surface-card border border-light-outline rounded-md p-4 sm:p-5 flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline pb-3">
          <span className="font-headline text-xs font-bold text-light-on-surface uppercase tracking-wide">
            WHO PAYS WHOM?
          </span>
          <span
            className={`font-mono text-xs px-2.5 py-0.5 rounded font-semibold ${
              isRed
                ? "bg-verdict-red-bg text-verdict-red-text"
                : isAmber
                ? "bg-verdict-amber-bg text-verdict-amber-text"
                : "bg-verdict-green-bg text-verdict-green-text"
            }`}
          >
            {directionTagLabel}
          </span>
        </div>

        {/* Visual Money Flow Diagram */}
        <div className="obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded p-4 sm:p-5 flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex flex-col items-center md:items-start text-center md:text-left">
            <span className="font-mono text-[11px] text-dark-on-surface-muted uppercase">
              FROM
            </span>
            <span className="font-headline text-base font-bold text-dark-on-surface">
              {result.money_card.from_party}
            </span>
          </div>

          <div className="flex flex-col items-center gap-1.5">
            <div className="flex items-center gap-2">
              <span className="hidden md:block h-px w-8 bg-dark-outline" />
              <motion.span
                initial={{ scale: 0.94 }}
                animate={{ scale: 1 }}
                transition={{ duration: 0.16 }}
                className={`font-mono text-sm sm:text-base font-semibold px-3 py-1 rounded tabular-nums ${amountBadgeColor}`}
              >
                {amountBadgeText}
              </motion.span>
              <ArrowRight className="hidden md:block w-4 h-4 text-dark-primary" aria-hidden="true" />
              <ArrowDown className="md:hidden w-4 h-4 text-dark-primary" aria-hidden="true" />
            </div>
            <span className="font-body text-[11px] text-dark-on-surface-muted">
              {result.upi_details
                ? result.upi_details.action === "mandate"
                  ? "Sets up automatic future payments"
                  : "When you enter your UPI PIN"
                : "Opens in your web browser"}
            </span>
          </div>

          <div className="flex flex-col items-center md:items-end text-center md:text-right max-w-full overflow-hidden">
            <span className="font-mono text-[11px] text-dark-on-surface-muted uppercase">
              GOES TO
            </span>
            <span className="font-headline text-base font-bold text-dark-on-surface truncate max-w-[260px]">
              {result.money_card.to_party}
            </span>
            {result.money_card.to_vpa && (
              <span className="font-mono text-xs text-dark-primary break-all">
                UPI ID: {result.money_card.to_vpa}
              </span>
            )}
          </div>
        </div>

        <p className="font-body text-sm sm:text-base text-light-on-surface leading-relaxed">
          {result.money_card.plain_english_summary}
        </p>

        {/* Contradiction Alert */}
        {result.contradiction.detected && result.contradiction.explanation && (
          <div className="bg-verdict-red-bg text-verdict-red-text border border-verdict-red rounded p-3.5 flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="flex flex-col gap-1">
              <span className="font-headline text-sm font-bold">
                Warning: The Message Does Not Match This QR
              </span>
              <p className="font-body text-sm leading-snug">
                {result.contradiction.explanation}
              </p>
            </div>
          </div>
        )}

        {/* Shop Verification Box */}
        {result.merchant_check.status !== "not_checked" && (
          <div
            className={`rounded border p-3.5 flex items-start gap-3 ${
              result.merchant_check.status === "verified_match"
                ? "bg-verdict-green-bg text-verdict-green-text border-verdict-green"
                : result.merchant_check.status === "tamper_mismatch"
                ? "bg-verdict-red-bg text-verdict-red-text border-verdict-red"
                : "bg-light-surface-low text-light-on-surface border-light-outline"
            }`}
          >
            <Store className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="flex flex-col gap-0.5">
              <span className="font-headline text-sm font-bold">
                {result.merchant_check.status === "verified_match"
                  ? "Verified Shop Match"
                  : result.merchant_check.status === "tamper_mismatch"
                  ? "Fake / Swapped Shop Sticker!"
                  : "Personal Account (Not a Verified Shop)"}
              </span>
              <span className="font-body text-sm">{result.merchant_check.message}</span>
            </div>
          </div>
        )}

        {/* Website Link Trace Summary */}
        {result.url_trace && (
          <div className="bg-light-surface-low border border-light-outline rounded p-3.5 flex flex-col gap-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-headline text-xs font-bold text-light-on-surface">
                Where This Link Leads
              </span>
              {result.url_trace.lookalike_brand && (
                <span className="font-mono text-xs px-2 py-0.5 rounded bg-verdict-red-bg text-verdict-red-text font-semibold">
                  PRETENDING TO BE {result.url_trace.lookalike_brand.toUpperCase()}
                </span>
              )}
            </div>
            <p className="font-mono text-xs text-light-on-surface-muted break-all">
              {result.url_trace.final_url}
            </p>
          </div>
        )}
      </div>

      {/* Plain-English Reasons List */}
      {result.risk_factors.length > 0 && (
        <div className="flex flex-col gap-2.5">
          <span className="font-headline text-xs font-bold text-light-on-surface-muted uppercase tracking-wide">
            What We Found
          </span>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {result.risk_factors.map((factor, idx) => {
              const num = String(idx + 1).padStart(2, "0");
              const badgeText =
                factor.points >= 40
                  ? "HIGH RISK"
                  : factor.points > 0
                  ? "CAUTION"
                  : "TRUSTED";
              const badgeClass =
                factor.points >= 40
                  ? "text-verdict-red"
                  : factor.points > 0
                  ? "text-verdict-amber"
                  : "text-verdict-green";
              return (
                <article
                  key={`${factor.code}-${idx}`}
                  className="bg-light-surface-card border border-light-outline rounded-md p-4 flex flex-col gap-1.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-semibold text-accent tabular-nums">
                      {num}
                    </span>
                    <span className={`font-mono text-[11px] font-semibold ${badgeClass}`}>
                      {badgeText}
                    </span>
                  </div>
                  <h3 className="font-headline text-sm font-bold text-light-on-surface">
                    {factor.title}
                  </h3>
                  <p className="font-body text-xs text-light-on-surface-muted leading-relaxed">
                    {factor.detail}
                  </p>
                </article>
              );
            })}
          </div>
        </div>
      )}

      {/* 1-Tap Safe UPI App Action Footer */}
      <div className="bg-light-surface-low border border-light-outline rounded-md p-4 flex flex-col gap-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            {isRed ? (
              <Lock className="w-5 h-5 text-verdict-red shrink-0 mt-0.5" aria-hidden="true" />
            ) : isAmber ? (
              <AlertTriangle className="w-5 h-5 text-verdict-amber shrink-0 mt-0.5" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="w-5 h-5 text-verdict-green shrink-0 mt-0.5" aria-hidden="true" />
            )}
            <div className="flex flex-col">
              <span className="font-headline text-sm font-bold text-light-on-surface">
                {isRed
                  ? "Payment Blocked to Protect Your Money"
                  : !result.handoff_uri
                  ? "Website Checked (Not a Direct UPI Payment)"
                  : isAmber
                  ? "Check the Recipient's Name Before Paying"
                  : "Verified Safe — Ready to Pay"}
              </span>
              <span className="font-body text-xs text-light-on-surface-muted">
                {result.recommended_action}
              </span>
            </div>
          </div>

          {canLaunchUpi && result.handoff_uri ? (
            <a
              href={result.handoff_uri}
              className="inline-flex items-center justify-center gap-2 bg-verdict-green text-white px-5 py-2.5 rounded border border-verdict-green font-headline text-sm font-semibold whitespace-nowrap shrink-0 hover:opacity-95 transition-opacity"
            >
              <ExternalLink className="w-4 h-4" aria-hidden="true" />
              <span>Pay in UPI App</span>
            </a>
          ) : (
            <button
              type="button"
              disabled
              className="inline-flex items-center justify-center gap-2 bg-light-surface-high text-light-on-surface-muted px-5 py-2.5 rounded border border-light-outline font-headline text-sm font-semibold opacity-75 cursor-not-allowed whitespace-nowrap shrink-0"
            >
              <Ban className="w-4 h-4" aria-hidden="true" />
              <span>
                {isRed
                  ? "Blocked — Do Not Pay"
                  : result.handoff_uri
                  ? "Confirm Below First"
                  : "No UPI Payment"}
              </span>
            </button>
          )}
        </div>

        {isAmber && result.handoff_uri && (
          <label className="flex items-center gap-2 pt-2 border-t border-light-outline cursor-pointer select-none">
            <input
              type="checkbox"
              checked={amberConfirmed}
              onChange={(e) => setAmberConfirmed(e.target.checked)}
              className="w-4 h-4 rounded border-light-outline accent-verdict-amber"
            />
            <span className="font-body text-xs text-light-on-surface">
              I have verified this person&apos;s real name directly and want to open my UPI app.
            </span>
          </label>
        )}
      </div>
    </motion.div>
  );
}
