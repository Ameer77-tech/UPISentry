"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Camera, CameraOff, RefreshCw, Smartphone } from "lucide-react";

interface QrCameraScannerProps {
  onDecoded: (decodedText: string) => void;
  onCaptureFile: (file: File) => void;
}

export function QrCameraScanner({ onDecoded, onCaptureFile }: QrCameraScannerProps) {
  const rawId = useId().replace(/:/g, "");
  const containerId = `upisentry-qr-${rawId}`;
  const scannerRef = useRef<{ stop: () => Promise<void>; clear: () => void } | null>(null);
  const [status, setStatus] = useState<"idle" | "starting" | "scanning" | "error">("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const stopCamera = async () => {
    const inst = scannerRef.current;
    scannerRef.current = null;
    if (inst) {
      try {
        await inst.stop();
      } catch {
        // Ignore if already stopped
      }
      try {
        inst.clear();
      } catch {
        // Ignore cleanup errors
      }
    }
    setStatus("idle");
  };

  const startCamera = async () => {
    setErrorMessage(null);
    setStatus("starting");

    if (
      typeof window === "undefined" ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia
    ) {
      setStatus("error");
      setErrorMessage(
        "Live webcam requires localhost or HTTPS. Use 'Take Photo with Phone Camera' or 'Upload QR' below."
      );
      return;
    }

    try {
      const { Html5Qrcode } = await import("html5-qrcode");
      const html5QrCode = new Html5Qrcode(containerId);
      scannerRef.current = html5QrCode;

      await html5QrCode.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 220, height: 220 } },
        (decodedText) => {
          onDecoded(decodedText);
          void stopCamera();
        },
        () => {
          // Per-frame non-QR miss; safe to ignore
        }
      );
      setStatus("scanning");
    } catch (err) {
      setStatus("error");
      const msg =
        err instanceof Error
          ? err.message
          : "Camera permission denied or no camera available.";
      setErrorMessage(
        `${msg} — You can also snap a photo using the button below or upload a QR screenshot.`
      );
    }
  };

  useEffect(() => {
    return () => {
      void stopCamera();
    };
  }, []);

  return (
    <div className="bg-light-surface-low border border-light-outline rounded p-4 flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <span className="font-headline text-xs font-semibold text-light-on-surface">
          Point Camera at Any QR Code
        </span>
        {status === "scanning" ? (
          <button
            type="button"
            onClick={() => void stopCamera()}
            className="inline-flex items-center gap-1.5 px-3 py-1 rounded border border-verdict-red bg-verdict-red-bg text-verdict-red-text font-headline text-xs font-semibold cursor-pointer"
          >
            <CameraOff className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Stop Camera</span>
          </button>
        ) : (
          <button
            type="button"
            onClick={() => void startCamera()}
            disabled={status === "starting"}
            className="inline-flex items-center gap-1.5 px-3 py-1 rounded border border-light-primary bg-light-primary text-white font-headline text-xs font-semibold hover:bg-accent transition-colors cursor-pointer disabled:opacity-60"
          >
            {status === "starting" ? (
              <RefreshCw className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Camera className="w-3.5 h-3.5" aria-hidden="true" />
            )}
            <span>{status === "starting" ? "Starting..." : "Start Camera"}</span>
          </button>
        )}
      </div>

      <div
        id={containerId}
        className="w-full min-h-[210px] rounded bg-dark-surface border border-dark-outline flex items-center justify-center overflow-hidden"
      >
        {status !== "scanning" && (
          <div className="p-6 text-center flex flex-col items-center gap-2">
            <Camera className="w-7 h-7 text-dark-on-surface-muted" aria-hidden="true" />
            <p className="font-body text-xs text-dark-on-surface-muted max-w-xs">
              Point your camera at any UPI QR standee or WhatsApp QR code on another screen.
            </p>
          </div>
        )}
      </div>

      {errorMessage && (
        <p className="font-body text-xs text-verdict-amber-text bg-verdict-amber-bg border border-verdict-amber rounded p-2.5">
          {errorMessage}
        </p>
      )}

      {/* Native phone camera capture fallback (works on HTTP LAN IPs too) */}
      <label className="inline-flex items-center justify-center gap-2 w-full px-4 py-2 rounded border border-light-outline bg-light-surface-card text-light-on-surface font-headline text-xs font-semibold hover:bg-light-surface cursor-pointer transition-colors">
        <Smartphone className="w-4 h-4 text-accent" aria-hidden="true" />
        <span>Take Photo with Phone Camera / Choose Image</span>
        <input
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) onCaptureFile(file);
            e.target.value = "";
          }}
        />
      </label>
    </div>
  );
}
