"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { motion } from "framer-motion";
import {
  Camera,
  FileImage,
  Link2,
  Loader2,
  RotateCcw,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { MoneyDirectionCard } from "@/components/MoneyDirectionCard";
import { QrCameraScanner } from "@/components/QrCameraScanner";
import { analyzePayload, decodeQrImage, fetchMerchants } from "@/lib/api";
import type { AnalyzeResponse, MerchantRecord } from "@/lib/types";

type InputMode = "camera" | "upload" | "paste";

function SafeScannerContent() {
  const searchParams = useSearchParams();

  const [mode, setMode] = useState<InputMode>("upload");
  const [merchants, setMerchants] = useState<MerchantRecord[]>([]);

  const [payload, setPayload] = useState<string>("");
  const [contextText, setContextText] = useState<string>("");
  const [merchantTag, setMerchantTag] = useState<string>("");
  const [checkLiveUrl, setCheckLiveUrl] = useState<boolean>(true);
  const [uploadedPreviewUrl, setUploadedPreviewUrl] = useState<string | null>(null);

  const [loading, setLoading] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [decodeBanner, setDecodeBanner] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);

  useEffect(() => {
    return () => {
      if (uploadedPreviewUrl) {
        URL.revokeObjectURL(uploadedPreviewUrl);
      }
    };
  }, [uploadedPreviewUrl]);

  const runAnalysis = useCallback(
    async (
      targetPayload: string,
      targetContext?: string,
      targetMerchant?: string,
      liveCheck = checkLiveUrl
    ) => {
      if (!targetPayload.trim()) {
        setError("Please upload a QR image, scan with camera, or paste a payment link.");
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const res = await analyzePayload({
          payload: targetPayload.trim(),
          context_text: targetContext?.trim() || null,
          merchant_tag: targetMerchant?.trim() || null,
          check_live_url: liveCheck,
        });
        setResult(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not check this QR or link.");
      } finally {
        setLoading(false);
      }
    },
    [checkLiveUrl]
  );

  useEffect(() => {
    let active = true;
    async function bootstrap() {
      try {
        const merchantList = await fetchMerchants();
        if (!active) return;
        setMerchants(merchantList);

        const sharedUrl = searchParams.get("url");
        const sharedText = searchParams.get("text");
        if (sharedUrl || sharedText) {
          const incomingPayload = sharedUrl || sharedText || "";
          const incomingCtx = sharedUrl && sharedText ? sharedText : "";
          setMode("paste");
          setPayload(incomingPayload);
          setContextText(incomingCtx);
          void runAnalysis(incomingPayload, incomingCtx, "");
        }
      } catch (err) {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Could not reach the safety checker service."
        );
      }
    }
    void bootstrap();
    return () => {
      active = false;
    };
  }, [searchParams, runAnalysis]);

  const handleClear = () => {
    if (uploadedPreviewUrl) {
      URL.revokeObjectURL(uploadedPreviewUrl);
    }
    setUploadedPreviewUrl(null);
    setPayload("");
    setContextText("");
    setMerchantTag("");
    setDecodeBanner(null);
    setResult(null);
    setError(null);
  };

  const handleImageFile = async (file: File) => {
    setUploading(true);
    setError(null);
    setDecodeBanner(null);

    if (uploadedPreviewUrl) {
      URL.revokeObjectURL(uploadedPreviewUrl);
    }
    const nextPreview = URL.createObjectURL(file);
    setUploadedPreviewUrl(nextPreview);

    try {
      const resp = await decodeQrImage(file, {
        contextText,
        merchantTag,
        checkLiveUrl,
      });
      if (!resp.decoded || !resp.raw_payload) {
        setError(resp.message);
        return;
      }
      setPayload(resp.raw_payload);
      setDecodeBanner("QR code read from your image!");
      if (resp.analysis) {
        setResult(resp.analysis);
      } else {
        await runAnalysis(resp.raw_payload, contextText, merchantTag);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not read QR from this image.");
    } finally {
      setUploading(false);
    }
  };

  const handleCameraDecoded = (decodedText: string) => {
    setPayload(decodedText);
    setDecodeBanner("QR code scanned via camera!");
    void runAnalysis(decodedText, contextText, merchantTag);
  };

  return (
    <div className="max-w-[1360px] w-full mx-auto px-4 sm:px-6 py-6 sm:py-8">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6 pb-4 border-b border-light-outline">
        <div>
          <span className="font-mono text-xs text-light-primary uppercase font-semibold">
            PRE-PAYMENT SAFETY CHECK
          </span>
          <h1 className="font-headline text-2xl sm:text-3xl font-bold text-light-on-surface">
            Check a QR Code or Payment Link
          </h1>
        </div>
        {(payload || contextText || result) && (
          <button
            type="button"
            onClick={handleClear}
            className="inline-flex items-center gap-1.5 self-start sm:self-auto px-3 py-1.5 rounded border border-light-outline bg-light-surface-card text-light-on-surface font-headline text-xs font-semibold hover:bg-light-surface-low cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Reset</span>
          </button>
        )}
      </div>

      {/* Two-Column Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-start">
        {/* Left Column: Real Inputs */}
        <section className="lg:col-span-5 bg-light-surface-card border border-light-outline rounded-md p-4 sm:p-5 flex flex-col gap-5">
          {/* Mode Tabs */}
          <div
            role="tablist"
            aria-label="How would you like to check?"
            className="grid grid-cols-3 gap-1 p-1 bg-light-surface-low border border-light-outline rounded-md"
          >
            {(
              [
                { id: "upload", label: "Upload Image", Icon: Upload },
                { id: "camera", label: "Camera", Icon: Camera },
                { id: "paste", label: "Paste Link", Icon: Link2 },
              ] as const
            ).map(({ id, label, Icon }) => {
              const selected = mode === id;
              return (
                <button
                  key={id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onClick={() => setMode(id)}
                  className={`relative inline-flex items-center justify-center gap-1 sm:gap-1.5 px-1.5 sm:px-2 py-2 rounded font-headline text-[11px] sm:text-xs font-semibold whitespace-nowrap cursor-pointer transition-colors ${
                    selected
                      ? "text-light-on-surface"
                      : "text-light-on-surface-muted hover:text-light-on-surface"
                  }`}
                >
                  {selected && (
                    <motion.span
                      layoutId="scanner-mode-pill"
                      transition={{ type: "spring", stiffness: 500, damping: 38 }}
                      className="absolute inset-0 bg-light-surface-card border border-light-outline rounded shadow-xs"
                    />
                  )}
                  <Icon className="relative z-10 w-3.5 h-3.5" aria-hidden="true" />
                  <span className="relative z-10">{label}</span>
                </button>
              );
            })}
          </div>

          {/* Mode-Specific Panel */}
          {mode === "camera" && (
            <QrCameraScanner
              onDecoded={handleCameraDecoded}
              onCaptureFile={(file) => void handleImageFile(file)}
            />
          )}

          {mode === "upload" && (
            <label className="bg-light-surface-low border border-dashed border-light-primary/60 rounded-md p-6 flex flex-col items-center justify-center gap-2 text-center cursor-pointer hover:bg-light-primary-container/30 transition-colors">
              {uploading ? (
                <Loader2 className="w-7 h-7 text-light-primary animate-spin" />
              ) : (
                <FileImage className="w-7 h-7 text-light-primary" />
              )}
              <span className="font-headline text-sm font-bold text-light-on-surface">
                {uploading
                  ? "Reading QR from your image..."
                  : "Upload QR Photo or Payment Screenshot"}
              </span>
              <span className="font-body text-xs text-light-on-surface-muted max-w-xs">
                Supports light or dark mode QR screenshots (PhonePe, GPay, Paytm, WhatsApp).
              </span>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp,image/*"
                className="sr-only"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void handleImageFile(f);
                  e.target.value = "";
                }}
              />
            </label>
          )}

          {decodeBanner && (
            <div className="bg-verdict-green-bg text-verdict-green-text border border-verdict-green rounded px-3 py-2 font-body text-xs font-medium">
              {decodeBanner}
            </div>
          )}

          {/* Uploaded Image Preview (if any) + Decoded/Pasted Payload */}
          <div className="bg-light-surface-low border border-light-outline rounded p-3.5 flex flex-col sm:flex-row gap-3.5 items-start">
            {uploadedPreviewUrl && (
              <div className="shrink-0 bg-white border border-light-outline rounded p-1.5 self-center sm:self-start">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={uploadedPreviewUrl}
                  alt="Uploaded QR screenshot"
                  className="w-[88px] h-[88px] object-contain rounded"
                />
              </div>
            )}

            <label className="flex flex-col gap-1.5 w-full">
              <span className="font-headline text-xs font-semibold text-light-on-surface">
                QR Code Details or Payment Link
              </span>
              <textarea
                rows={3}
                value={payload}
                onChange={(e) => setPayload(e.target.value)}
                placeholder="Paste any upi:// link, website link, or upload/scan a QR code above"
                className="w-full rounded border border-light-outline bg-light-surface-card px-3 py-2 font-mono text-xs text-light-on-surface focus:outline-2 focus:outline-light-primary"
              />
            </label>
          </div>

          {/* WhatsApp / SMS Context */}
          <label className="flex flex-col gap-1.5">
            <span className="font-headline text-xs font-semibold text-light-on-surface">
              Message That Came With It (Optional — helps catch lies)
            </span>
            <textarea
              rows={2}
              value={contextText}
              onChange={(e) => setContextText(e.target.value)}
              placeholder="Paste the WhatsApp or SMS message you received alongside this QR or link"
              className="w-full rounded border border-light-outline bg-light-surface-card px-3 py-2 font-body text-sm text-light-on-surface focus:outline-2 focus:outline-light-primary"
            />
          </label>

          {/* Shop Sticker Check */}
          <label className="flex flex-col gap-1.5">
            <span className="font-headline text-xs font-semibold text-light-on-surface">
              Are You Paying at a Registered Shop? (Optional)
            </span>
            <select
              value={merchantTag}
              onChange={(e) => setMerchantTag(e.target.value)}
              className="w-full rounded border border-light-outline bg-light-surface-card px-3 py-2 font-body text-sm text-light-on-surface focus:outline-2 focus:outline-light-primary"
            >
              <option value="">No / Checking a personal QR or link</option>
              {merchants.map((m) => (
                <option key={m.merchant_tag} value={m.merchant_tag}>
                  {m.business_name} {m.city ? `(${m.city})` : ""}
                </option>
              ))}
            </select>
          </label>

          <div className="flex items-center justify-between gap-3 pt-1">
            <label className="inline-flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={checkLiveUrl}
                onChange={(e) => setCheckLiveUrl(e.target.checked)}
                className="w-4 h-4 accent-light-primary"
              />
              <span className="font-body text-xs text-light-on-surface-muted">
                Follow shortened links
              </span>
            </label>

            <button
              type="button"
              disabled={loading || !payload.trim()}
              onClick={() => void runAnalysis(payload, contextText, merchantTag)}
              className="inline-flex items-center justify-center gap-2 bg-light-primary text-white px-5 py-2.5 rounded border border-light-primary font-headline text-sm font-semibold hover:bg-accent transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              ) : (
                <SearchCheck className="w-4 h-4" aria-hidden="true" />
              )}
              <span>{loading ? "Checking..." : "Check If It's Safe"}</span>
            </button>
          </div>
        </section>

        {/* Right Column: Live Safety Verdict & Who Pays Whom Card */}
        <section className="lg:col-span-7 flex flex-col gap-4">
          {error && (
            <div className="bg-verdict-red-bg text-verdict-red-text border border-verdict-red rounded-md p-4 flex items-start gap-3">
              <ShieldAlert className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="flex flex-col gap-1">
                <span className="font-headline text-sm font-bold">Could Not Complete Check</span>
                <p className="font-body text-sm">{error}</p>
              </div>
            </div>
          )}

          {result ? (
            <MoneyDirectionCard result={result} />
          ) : (
            <div className="bg-light-surface-card border border-light-outline rounded-md p-10 text-center flex flex-col items-center gap-3">
              {loading ? (
                <>
                  <Loader2 className="w-7 h-7 text-light-primary animate-spin" />
                  <p className="font-body text-sm text-light-on-surface-muted">
                    Checking where the money goes and scanning for tricks...
                  </p>
                </>
              ) : (
                <>
                  <ShieldCheck className="w-8 h-8 text-light-on-surface-muted" aria-hidden="true" />
                  <h2 className="font-headline text-base font-bold text-light-on-surface">
                    Ready to Check Any QR Code or Link
                  </h2>
                  <p className="font-body text-sm text-light-on-surface-muted max-w-md">
                    Upload a QR screenshot, scan using your camera, or paste any payment
                    link on the left to see who gets paid before entering your UPI PIN.
                  </p>
                </>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export default function ScanPage() {
  return (
    <AppShell>
      <Suspense
        fallback={
          <div className="max-w-[1360px] mx-auto px-4 sm:px-6 py-12 font-body text-sm text-light-on-surface-muted">
            Loading safety checker...
          </div>
        }
      >
        <SafeScannerContent />
      </Suspense>
    </AppShell>
  );
}
