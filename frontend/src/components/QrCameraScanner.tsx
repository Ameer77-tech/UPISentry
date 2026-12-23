"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Camera, CameraOff, RefreshCw, ScanLine, Smartphone } from "lucide-react";

interface CameraOption {
  id: string;
  label: string;
}

interface QrCameraScannerProps {
  onDecoded: (decodedText: string) => void;
  onCaptureFile: (file: File) => void;
}

export function QrCameraScanner({ onDecoded, onCaptureFile }: QrCameraScannerProps) {
  const rawId = useId().replace(/:/g, "");
  const containerId = `upisentry-qr-${rawId}`;
  const scannerRef = useRef<{
    stop: () => Promise<void>;
    clear: () => void;
  } | null>(null);
  const mountedRef = useRef(true);

  const [cameras, setCameras] = useState<CameraOption[]>([]);
  const [selectedCameraId, setSelectedCameraId] = useState<string>("");
  const [status, setStatus] = useState<"idle" | "starting" | "scanning" | "error">("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const stopCamera = async () => {
    const inst = scannerRef.current;
    scannerRef.current = null;
    if (inst) {
      try {
        await inst.stop();
      } catch {
        // Safe to ignore if already stopped
      }
      try {
        inst.clear();
      } catch {
        // Safe to ignore cleanup errors
      }
    }
    if (mountedRef.current) {
      setStatus("idle");
    }
  };

  const loadCameras = async () => {
    if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      return [] as CameraOption[];
    }
    try {
      const { Html5Qrcode } = await import("html5-qrcode");
      const list = await Html5Qrcode.getCameras();
      const mapped = (list || []).map((cam, idx) => ({
        id: cam.id,
        label: cam.label || `Camera ${idx + 1}`,
      }));
      if (mountedRef.current) {
        setCameras(mapped);
        if (mapped.length > 0 && !selectedCameraId) {
          const rear = mapped.find((c) => /back|rear|environment/i.test(c.label));
          setSelectedCameraId((rear || mapped[0]).id);
        }
      }
      return mapped;
    } catch {
      return [] as CameraOption[];
    }
  };

  const startCamera = async (overrideCameraId?: string) => {
    setErrorMessage(null);
    setStatus("starting");

    if (
      typeof window === "undefined" ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia
    ) {
      setStatus("error");
      setErrorMessage(
        "Live camera requires localhost or HTTPS. Use 'Take Photo with Phone Camera / Choose Image' below."
      );
      return;
    }

    await stopCamera();
    if (mountedRef.current) setStatus("starting");

    try {
      const { Html5Qrcode } = await import("html5-qrcode");

      let available = cameras;
      if (available.length === 0) {
        available = await loadCameras();
      }

      const targetId = overrideCameraId || selectedCameraId;
      let cameraConfig: string | { facingMode: string };
      if (targetId && available.some((c) => c.id === targetId)) {
        cameraConfig = targetId;
      } else if (available.length > 0) {
        const preferred = available.find((c) => /back|rear|environment/i.test(c.label)) || available[0];
        cameraConfig = preferred.id;
        if (mountedRef.current) setSelectedCameraId(preferred.id);
      } else {
        // Fallback works for both desktop/plugged-in cams and mobile cams
        cameraConfig = { facingMode: "environment" };
      }

      const html5QrCode = new Html5Qrcode(containerId);
      scannerRef.current = html5QrCode;

      await html5QrCode.start(
        cameraConfig,
        { fps: 10, qrbox: { width: 220, height: 220 }, aspectRatio: 1.333 },
        (decodedText) => {
          onDecoded(decodedText);
          void stopCamera();
        },
        () => {
          // Per-frame miss is expected
        }
      );

      if (mountedRef.current) {
        setStatus("scanning");
        // Refresh labels once camera permission is granted
        if (cameras.some((c) => /^Camera \d+$/.test(c.label)) || cameras.length === 0) {
          void loadCameras();
        }
      }
    } catch (err) {
      // Retry once with default user/external camera if environment facingMode failed
      try {
        const { Html5Qrcode } = await import("html5-qrcode");
        if (scannerRef.current) {
          await stopCamera();
        }
        const retryScanner = new Html5Qrcode(containerId);
        scannerRef.current = retryScanner;
        await retryScanner.start(
          { facingMode: "user" },
          { fps: 10, qrbox: { width: 220, height: 220 } },
          (decodedText) => {
            onDecoded(decodedText);
            void stopCamera();
          },
          () => undefined
        );
        if (mountedRef.current) {
          setStatus("scanning");
          void loadCameras();
        }
        return;
      } catch {
        // Fall through to clean error message
      }

      if (mountedRef.current) {
        setStatus("error");
        const msg =
          err instanceof Error
            ? err.message
            : "Camera permission denied or no camera available.";
        setErrorMessage(
          `${msg} — Check camera permission/selection above, or snap a photo using the button below.`
        );
      }
    }
  };

  // Capture the live video frame and run it through the backend multi-pass decoder
  // (handles dark-mode inverted PhonePe QRs & logo QRs that browser scanners miss)
  const captureCurrentFrame = () => {
    const wrapper = document.getElementById(containerId);
    const video = wrapper?.querySelector("video");
    if (!video || video.videoWidth === 0 || video.videoHeight === 0) {
      setErrorMessage("Video frame is not ready yet. Wait a second and try again.");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (blob) {
          const file = new File([blob], "camera-capture.jpg", { type: "image/jpeg" });
          onCaptureFile(file);
        }
      },
      "image/jpeg",
      0.92
    );
  };

  useEffect(() => {
    mountedRef.current = true;
    void loadCameras();
    return () => {
      mountedRef.current = false;
      void stopCamera();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="bg-light-surface-low border border-light-outline rounded p-4 flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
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

      {/* Camera Picker (for plugged-in USB / mobile virtual cameras) */}
      {cameras.length > 0 && (
        <label className="flex flex-col gap-1">
          <span className="font-body text-[11px] text-light-on-surface-muted">
            Select Camera (supports USB / phone-linked webcams)
          </span>
          <select
            value={selectedCameraId}
            onChange={(e) => {
              const nextId = e.target.value;
              setSelectedCameraId(nextId);
              if (status === "scanning") {
                void startCamera(nextId);
              }
            }}
            className="w-full rounded border border-light-outline bg-light-surface-card px-2.5 py-1.5 font-body text-xs text-light-on-surface"
          >
            {cameras.map((cam) => (
              <option key={cam.id} value={cam.id}>
                {cam.label}
              </option>
            ))}
          </select>
        </label>
      )}

      {/* IMPORTANT: Keep html5-qrcode target container strictly empty so React never collides with its DOM mutations */}
      <div className="relative w-full min-h-[220px] rounded bg-dark-surface border border-dark-outline overflow-hidden">
        <div id={containerId} className="w-full min-h-[220px]" />
        {status !== "scanning" && (
          <div className="absolute inset-0 p-6 text-center flex flex-col items-center justify-center gap-2 pointer-events-none">
            <Camera className="w-7 h-7 text-dark-on-surface-muted" aria-hidden="true" />
            <p className="font-body text-xs text-dark-on-surface-muted max-w-xs">
              Click &ldquo;Start Camera&rdquo; and point at any UPI QR standee or phone screen.
            </p>
          </div>
        )}
      </div>

      {/* Extra helper for dark-mode/logo QRs while live camera is active */}
      {status === "scanning" && (
        <button
          type="button"
          onClick={captureCurrentFrame}
          className="inline-flex items-center justify-center gap-2 w-full px-4 py-2 rounded border border-light-primary bg-light-primary-container text-light-on-primary-container font-headline text-xs font-semibold hover:opacity-90 cursor-pointer transition-opacity"
        >
          <ScanLine className="w-4 h-4" aria-hidden="true" />
          <span>Snap &amp; Deep-Scan Frame (Dark-Mode / Logo QRs)</span>
        </button>
      )}

      {errorMessage && (
        <p className="font-body text-xs text-verdict-amber-text bg-verdict-amber-bg border border-verdict-amber rounded p-2.5">
          {errorMessage}
        </p>
      )}

      {/* Native phone camera capture fallback */}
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
