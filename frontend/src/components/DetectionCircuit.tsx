"use client";

import { useState } from "react";
import { motion, useMotionTemplate, useMotionValue } from "framer-motion";
import { CheckCircle2, Lock, MessageSquareWarning, QrCode, ShieldAlert, ShieldCheck, Unlock } from "lucide-react";

interface CheckDiagramMode {
  id: string;
  label: string;
  inputOne: string;
  inputTwo: string;
  coreRule: string;
  outcomeType: "RED" | "GREEN";
  outcomeTitle: string;
  outcomeDetail: string;
  appAction: string;
}

const DIAGRAM_MODES: CheckDiagramMode[] = [
  {
    id: "lie",
    label: "Message Lie Check",
    inputOne: "Sender promises you will receive money or a refund",
    inputTwo: "QR code actually requests money OUT of your bank",
    coreRule: "Compares sender message promise vs. real UPI payment action",
    outcomeType: "RED",
    outcomeTitle: "DANGER — DO NOT PAY",
    outcomeDetail: "Shows exact amount leaving your account",
    appAction: "Payment blocked before UPI PIN screen",
  },
  {
    id: "sticker",
    label: "Shop Sticker Check",
    inputOne: "Shop you are paying at (from Verified Shop List)",
    inputTwo: "Payee UPI ID decoded from the counter QR sticker",
    coreRule: "Verifies scanned QR matches the shop's registered UPI ID",
    outcomeType: "RED",
    outcomeTitle: "DANGER — SWAPPED QR",
    outcomeDetail: "Warns when QR routes to a different personal account",
    appAction: "Payment blocked — prevents silent diversion",
  },
  {
    id: "link",
    label: "Fake Website Check",
    inputOne: "SMS alert or shortened link sent to your phone",
    inputTwo: "Final website address after following redirects",
    coreRule: "Detects lookalike bank domains & hidden payment triggers",
    outcomeType: "RED",
    outcomeTitle: "DANGER — FAKE WEBSITE",
    outcomeDetail: "Flags non-official bank & utility lookalikes",
    appAction: "Warns you before opening the site",
  },
  {
    id: "safe",
    label: "Verified Payment",
    inputOne: "Genuine purchase context or registered shop",
    inputTwo: "Valid merchant QR or official verified domain",
    coreRule: "Confirms recipient details and clean payment structure",
    outcomeType: "GREEN",
    outcomeTitle: "SAFE — VERIFIED",
    outcomeDetail: "Shows recipient name & exact rupee flow",
    appAction: "1-tap handoff to GPay, PhonePe, or Paytm",
  },
];

export function DetectionCircuit() {
  const [activeIdx, setActiveIdx] = useState(0);
  const mode = DIAGRAM_MODES[activeIdx];
  const isRed = mode.outcomeType === "RED";

  const mouseX = useMotionValue(240);
  const mouseY = useMotionValue(180);
  const spotlight = useMotionTemplate`radial-gradient(360px circle at ${mouseX}px ${mouseY}px, rgba(217, 56, 30, 0.14), transparent 75%)`;

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    mouseX.set(e.clientX - rect.left);
    mouseY.set(e.clientY - rect.top);
  };

  return (
    <motion.div
      onMouseMove={handleMouseMove}
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, ease: [0.2, 0, 0, 1] }}
      className="relative overflow-hidden obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded-lg p-5 sm:p-6 flex flex-col gap-5"
    >
      <motion.div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{ background: spotlight }}
      />

      <div className="relative z-10 flex flex-wrap items-center justify-between gap-3 border-b border-dark-outline pb-3">
        <span className="font-mono text-xs text-dark-on-surface-muted uppercase tracking-wider">
          HOW UPISENTRY CHECKS A PAYMENT
        </span>
        <span className="font-mono text-xs text-dark-primary font-semibold">
          INSTANT CHECK
        </span>
      </div>

      {/* Interactive Mode Selector */}
      <div className="relative z-10 flex flex-wrap gap-1.5" role="tablist" aria-label="Protection modes">
        {DIAGRAM_MODES.map((item, idx) => {
          const selected = idx === activeIdx;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => setActiveIdx(idx)}
              className={`px-2.5 py-1 rounded font-headline text-xs border transition-colors cursor-pointer ${
                selected
                  ? "bg-accent text-white border-accent font-semibold"
                  : "bg-dark-surface-low text-dark-on-surface-muted border-dark-outline hover:text-dark-on-surface hover:border-dark-primary/50"
              }`}
            >
              {item.label}
            </button>
          );
        })}
      </div>

      {/* Input Cards */}
      <div className="relative z-10 grid grid-cols-1 sm:grid-cols-2 gap-3">
        <motion.div
          key={`in1-${mode.id}`}
          initial={{ opacity: 0.65, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.18 }}
          className="bg-dark-surface-low border border-dark-outline rounded p-3.5 flex flex-col gap-1.5"
        >
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] text-dark-on-surface-muted">INPUT 1</span>
            <MessageSquareWarning className="w-4 h-4 text-dark-on-surface-muted" aria-hidden="true" />
          </div>
          <span className="font-headline text-sm font-semibold text-dark-on-surface">
            Context You Provide
          </span>
          <p className="font-body text-xs text-dark-on-surface-muted break-words">
            {mode.inputOne}
          </p>
        </motion.div>

        <motion.div
          key={`in2-${mode.id}`}
          initial={{ opacity: 0.65, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.18 }}
          className="bg-dark-surface-low border border-dark-outline rounded p-3.5 flex flex-col gap-1.5"
        >
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] text-dark-on-surface-muted">INPUT 2</span>
            <QrCode className="w-4 h-4 text-dark-on-surface-muted" aria-hidden="true" />
          </div>
          <span className="font-headline text-sm font-semibold text-dark-on-surface">
            Scanned QR or Link
          </span>
          <p className="font-body text-xs text-dark-on-surface-muted break-words">
            {mode.inputTwo}
          </p>
        </motion.div>
      </div>

      {/* Flow Beam -> UpiSentry Check */}
      <div className="relative z-10 flex flex-col items-center">
        <div className="w-full grid grid-cols-2 px-10">
          {[0, 1].map((lane) => (
            <div key={lane} className="relative h-5 flex justify-center">
              <div className="w-px h-full bg-dark-outline" />
              <motion.span
                key={`pulse-${mode.id}-${lane}`}
                initial={{ y: -2, opacity: 0 }}
                animate={{ y: 18, opacity: [0, 1, 0] }}
                transition={{ duration: 1.2, repeat: Infinity, delay: lane * 0.25, ease: "linear" }}
                className="absolute top-0 w-1.5 h-2 rounded-full bg-dark-primary"
              />
            </div>
          ))}
        </div>

        <div className="w-full bg-dark-surface-card border border-accent rounded p-3.5 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded bg-dark-surface border border-dark-outline flex items-center justify-center shrink-0">
              <ShieldCheck className="w-5 h-5 text-accent" aria-hidden="true" />
            </div>
            <div className="flex flex-col">
              <span className="font-headline text-sm font-semibold text-dark-on-surface">
                UpiSentry Safety Engine
              </span>
              <span className="font-body text-xs text-dark-on-surface-muted">
                {mode.coreRule}
              </span>
            </div>
          </div>
        </div>

        <div className="relative h-5 flex justify-center">
          <div className="w-px h-full bg-dark-outline" />
          <motion.span
            key={`out-pulse-${mode.id}`}
            initial={{ y: -2, opacity: 0 }}
            animate={{ y: 18, opacity: [0, 1, 0] }}
            transition={{ duration: 1.2, repeat: Infinity, delay: 0.45, ease: "linear" }}
            className={`absolute top-0 w-1.5 h-2 rounded-full ${
              isRed ? "bg-red-400" : "bg-emerald-400"
            }`}
          />
        </div>
      </div>

      {/* Output Answer */}
      <motion.div
        key={`out-${mode.id}`}
        initial={{ opacity: 0.65, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.18 }}
        className="relative z-10 grid grid-cols-1 sm:grid-cols-2 gap-3"
      >
        <div
          className={`rounded p-3.5 border flex flex-col gap-1 ${
            isRed
              ? "bg-verdict-red-bg text-verdict-red-text border-verdict-red"
              : "bg-verdict-green-bg text-verdict-green-text border-verdict-green"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] font-semibold uppercase">
              CLEAR RESULT
            </span>
            {isRed ? (
              <ShieldAlert className="w-4 h-4 shrink-0" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
            )}
          </div>
          <span className="font-headline text-base font-bold">{mode.outcomeTitle}</span>
          <span className="font-body text-xs font-medium">{mode.outcomeDetail}</span>
        </div>

        <div className="bg-dark-surface-low border border-dark-outline rounded p-3.5 flex flex-col justify-between gap-1">
          <div className="flex items-center justify-between">
            <span className="font-mono text-[11px] text-dark-on-surface-muted uppercase">
              YOUR UPI APP
            </span>
            {isRed ? (
              <Lock className="w-4 h-4 text-dark-on-surface-muted" aria-hidden="true" />
            ) : (
              <Unlock className="w-4 h-4 text-emerald-400" aria-hidden="true" />
            )}
          </div>
          <span className="font-headline text-sm font-semibold text-dark-on-surface">
            GPay / PhonePe / Paytm
          </span>
          <span className="font-body text-xs text-dark-on-surface-muted">
            {mode.appAction}
          </span>
        </div>
      </motion.div>
    </motion.div>
  );
}
