import type {
  AnalyzeRequest,
  AnalyzeResponse,
  HealthResponse,
  MerchantCreateRequest,
  MerchantRecord,
  QRDecodeResponse,
  ScanHistoryItem,
  ThreatIndicatorRecord,
  ThreatReportRequest,
} from "./types";

const DEFAULT_TIMEOUT_MS = 8000;

async function requestJson<T>(
  url: string,
  options: RequestInit = {},
  timeoutMs = DEFAULT_TIMEOUT_MS
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(url, {
      ...options,
      signal: controller.signal,
    });

    const isJson = res.headers.get("content-type")?.includes("application/json");
    const body = isJson ? await res.json().catch(() => null) : null;

    if (!res.ok) {
      const detail =
        (body && typeof body.detail === "string" && body.detail) ||
        (body && typeof body.message === "string" && body.message) ||
        `Request failed with status ${res.status}`;
      throw new Error(detail);
    }

    return body as T;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error("Risk engine timed out. Check if backend is running on port 8000.");
    }
    if (err instanceof Error) {
      throw err;
    }
    throw new Error("Unexpected network error.");
  } finally {
    clearTimeout(timer);
  }
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health", { cache: "no-store" });
}

export function analyzePayload(payload: AnalyzeRequest): Promise<AnalyzeResponse> {
  return requestJson<AnalyzeResponse>("/api/v1/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function decodeQrImage(
  file: File,
  opts?: { contextText?: string; merchantTag?: string; checkLiveUrl?: boolean }
): Promise<QRDecodeResponse> {
  const form = new FormData();
  form.append("file", file);
  if (opts?.contextText?.trim()) {
    form.append("context_text", opts.contextText.trim());
  }
  if (opts?.merchantTag?.trim()) {
    form.append("merchant_tag", opts.merchantTag.trim());
  }
  form.append("auto_analyze", "true");
  form.append("check_live_url", String(opts?.checkLiveUrl ?? true));

  return requestJson<QRDecodeResponse>("/api/v1/decode-qr-image", {
    method: "POST",
    body: form,
  });
}

export function fetchMerchants(): Promise<MerchantRecord[]> {
  return requestJson<MerchantRecord[]>("/api/v1/merchants", { cache: "no-store" });
}

export function registerMerchant(
  data: MerchantCreateRequest
): Promise<MerchantRecord> {
  return requestJson<MerchantRecord>("/api/v1/merchants", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function fetchThreats(): Promise<ThreatIndicatorRecord[]> {
  return requestJson<ThreatIndicatorRecord[]>("/api/v1/threats", { cache: "no-store" });
}

export function reportThreat(
  data: ThreatReportRequest
): Promise<ThreatIndicatorRecord> {
  return requestJson<ThreatIndicatorRecord>("/api/v1/threats/report", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function fetchRecentScans(limit = 15): Promise<ScanHistoryItem[]> {
  return requestJson<ScanHistoryItem[]>(`/api/v1/scans/recent?limit=${limit}`, {
    cache: "no-store",
  });
}
