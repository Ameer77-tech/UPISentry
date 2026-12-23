export type Verdict = "GREEN" | "AMBER" | "RED";
export type Severity = "high" | "medium" | "low" | "info";
export type PayloadType = "upi_uri" | "emvco_qr" | "url" | "plain_text";
export type DirectionType =
  | "OUTBOUND_DEBIT"
  | "RECURRING_MANDATE"
  | "EXTERNAL_WEB_LINK"
  | "INFO_ONLY";

export interface AnalyzeRequest {
  payload: string;
  context_text?: string | null;
  merchant_tag?: string | null;
  check_live_url?: boolean;
}

export interface ParsedUPIPayload {
  raw_uri: string;
  scheme: string;
  action: string;
  pa: string | null;
  vpa_handle: string | null;
  pn: string | null;
  am: number | null;
  am_raw: string | null;
  cu: string | null;
  tn: string | null;
  tr: string | null;
  mc: string | null;
  orgid: string | null;
  mode: string | null;
  sign_present: boolean;
  is_merchant_qr: boolean;
  is_signed_qr: boolean;
  emvco_crc_valid: boolean | null;
  parse_warnings: string[];
}

export interface URLTraceResult {
  original_url: string;
  final_url: string;
  hops: string[];
  shortener_used: boolean;
  resolved_live: boolean;
  network_status:
    | "ok"
    | "timeout"
    | "offline_or_blocked"
    | "ssrf_blocked"
    | "not_applicable";
  embedded_upi_intent: string | null;
  lookalike_brand: string | null;
  domain_risk_flags: string[];
}

export interface ContradictionResult {
  detected: boolean;
  claimed_intent: string | null;
  actual_action: string;
  ml_lure_probability: number;
  matched_phrases: string[];
  explanation: string | null;
}

export interface MerchantCheckResult {
  status:
    | "verified_match"
    | "tamper_mismatch"
    | "unregistered_personal"
    | "unregistered_merchant"
    | "not_checked";
  merchant_tag: string | null;
  expected_merchant_name: string | null;
  expected_vpa: string | null;
  scanned_vpa: string | null;
  message: string;
}

export interface RiskFactor {
  code: string;
  severity: Severity;
  points: number;
  title: string;
  detail: string;
}

export interface MoneyDirectionCardData {
  direction: DirectionType;
  from_party: string;
  to_party: string;
  to_vpa: string | null;
  amount_inr: number | null;
  headline: string;
  plain_english_summary: string;
}

export interface AnalyzeResponse {
  request_id: string;
  verdict: Verdict;
  risk_score: number;
  confidence: "high" | "medium" | "low";
  payload_type: PayloadType;
  safe_handoff_allowed: boolean;
  handoff_uri: string | null;
  money_card: MoneyDirectionCardData;
  upi_details: ParsedUPIPayload | null;
  url_trace: URLTraceResult | null;
  contradiction: ContradictionResult;
  merchant_check: MerchantCheckResult;
  risk_factors: RiskFactor[];
  recommended_action: string;
  latency_ms: number;
  analysis_mode: "hybrid" | "offline_local";
}

export interface MerchantRecord {
  merchant_tag: string;
  business_name: string;
  verified_vpa: string;
  mcc: string;
  city: string;
  is_verified: boolean;
  created_at: string;
}

export interface MerchantCreateRequest {
  merchant_tag: string;
  business_name: string;
  verified_vpa: string;
  mcc: string;
  city: string;
}

export interface ThreatIndicatorRecord {
  id: number;
  indicator_type: "vpa" | "domain" | "url";
  indicator_value: string;
  category: string;
  severity: "high" | "medium";
  source: string;
  notes: string;
  created_at: string;
}

export interface ThreatReportRequest {
  indicator_type: "vpa" | "domain" | "url";
  indicator_value: string;
  category: string;
  notes: string;
}

export interface ScanHistoryItem {
  request_id: string;
  payload_type: PayloadType;
  payload_preview: string;
  verdict: Verdict;
  risk_score: number;
  latency_ms: number;
  summary: string;
  created_at: string;
}

export interface QRDecodeResponse {
  decoded: boolean;
  raw_payload: string | null;
  decoder_method: string | null;
  message: string;
  analysis: AnalyzeResponse | null;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  database_ready: boolean;
  merchants_count: number;
  threats_count: number;
  recent_scans_count: number;
}
