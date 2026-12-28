import { getApiBase } from "./config";
import { parseSseBuffer } from "./parse-sse";
import type {
  DeleteResponse,
  HealthResponse,
  LoginResponse,
  MeResponse,
  PlanResponse,
  RegisterRequest,
  SubscriptionResponse,
  QRAnalyticsResponse,
  QRResponse,
  LinkClicksResponse,
  LinkDetailsResponse,
  LinkShortenerStatsResponse,
  ShortenLinkResponse,
  ShortLinkCreate,
  ShortLinkResponse,
  ShortLinkUpdate,
  UserCreate,
  UserDetailResponse,
  UserUpdate,
  StripeConfigResponse,
  CheckoutResponse,
  BillingPortalResponse,
  CloneBatchRequest,
  CloneBatchResponse,
  CloneStreamEvent,
  CloneJobSummary,
  CloakingScanResponse,
  AmpSitesResponse,
  AmpProcessRequest,
  AmpProcessResponse,
  AmpUploadResponse,
  AmpInspectUploadResponse,
  AmpValidationResult,
  IpCheckResponse,
} from "./types";

class ApiClientError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

async function parseError(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail.map((item: { msg?: string }) => item.msg ?? "Error").join(", ");
    }
  } catch {
    // ignore parse errors
  }
  return res.statusText || "Request failed";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${getApiBase()}${path}`, {
      credentials: "include",
      ...init,
      headers: init?.headers,
    });
  } catch (err) {
    const message =
      err instanceof Error && err.message === "Failed to fetch"
        ? "Could not reach the server. Check your connection and that the API is running."
        : err instanceof Error
          ? err.message
          : "Network request failed";
    throw new Error(message);
  }

  if (res.status === 401 && unauthorizedHandler && !path.startsWith("/auth/")) {
    unauthorizedHandler();
  }

  if (!res.ok) {
    throw new ApiClientError(await parseError(res), res.status);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

// Auth - session JWT stored in HttpOnly cookie by the API
export function login(email: string, password: string) {
  return request<LoginResponse>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export function register(data: RegisterRequest) {
  return request<LoginResponse>("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: data.email,
      password: data.password,
      confirmPassword: data.confirmPassword,
      fullName: data.fullName,
    }),
  });
}

export function isGoogleLoginEnabled() {
  return request<{ enabled: boolean }>("/auth/google/enabled").then((r) => r.enabled);
}

export function logout() {
  return request<{ message: string }>("/auth/logout", { method: "POST" });
}

export function refreshSession() {
  return request<LoginResponse>("/auth/refresh", { method: "POST" });
}

export function getMe() {
  return request<MeResponse>("/auth/me");
}

// System
export function getHealth() {
  return request<HealthResponse>("/health");
}

// Link Shortener
export function shortenLink(data: ShortLinkCreate) {
  return request<ShortenLinkResponse>("/shorten", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function getAllShortLinks() {
  return request<ShortLinkResponse[]>("/all");
}

export function getShortLinkStats(shortCode?: string) {
  const query = shortCode ? `?short_code=${encodeURIComponent(shortCode)}` : "";
  return request<LinkShortenerStatsResponse>(`/stats${query}`);
}

export function getLinkDetails(shortCode: string) {
  const { timeZone } = Intl.DateTimeFormat().resolvedOptions();
  return request<LinkDetailsResponse>(
    `/stats/${encodeURIComponent(shortCode)}?timezone=${encodeURIComponent(timeZone ?? "UTC")}`,
  );
}

export function getLinkClicks(shortCode: string, limit: number, offset: number) {
  return request<LinkClicksResponse>(
    `/stats/${encodeURIComponent(shortCode)}/clicks?limit=${limit}&offset=${offset}`,
  );
}

export function updateShortLink(shortCode: string, data: ShortLinkUpdate) {
  return request<ShortLinkResponse>(`/${encodeURIComponent(shortCode)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function deleteShortLink(shortCode: string) {
  return request<DeleteResponse>(`/${encodeURIComponent(shortCode)}`, {
    method: "DELETE",
  });
}

// QR Generator
export function createQr(formData: FormData) {
  return request<QRResponse>("/qr/all", {
    method: "POST",
    body: formData,
  });
}

export function getAllQrCodes() {
  return request<QRResponse[]>("/qr/all");
}

export function deleteQr(qrId: number) {
  return request<DeleteResponse>(`/qr/${qrId}`, {
    method: "DELETE",
  });
}

export function getQrAnalytics(qrId: number) {
  return request<QRAnalyticsResponse[]>(`/qr/${qrId}/analytics`);
}

async function fetchQrFile(qrId: number, kind: "image" | "download"): Promise<Blob> {
  const path = kind === "download" ? `/qr/${qrId}/download` : `/qr/${qrId}/image`;

  const res = await fetch(`${getApiBase()}${path}`, {
    credentials: "include",
  });

  if (res.status === 401 && unauthorizedHandler) {
    unauthorizedHandler();
  }

  if (!res.ok) {
    throw new ApiClientError(await parseError(res), res.status);
  }

  return res.blob();
}

export function fetchQrImage(qrId: number) {
  return fetchQrFile(qrId, "image");
}

export async function downloadQrImage(qrId: number, filename = `qr-${qrId}.png`) {
  const blob = await fetchQrFile(qrId, "download");
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

// Users (super admin)
export function getUsers() {
  return request<UserDetailResponse[]>("/users/all");
}

export function createUser(data: UserCreate) {
  return request<UserDetailResponse>("/users/all", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: data.email,
      password: data.password,
      fullName: data.fullName,
      role: data.role ?? "staff",
    }),
  });
}

export function updateUser(userId: number, data: UserUpdate) {
  return request<UserDetailResponse>(`/users/${userId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function deactivateUser(userId: number) {
  return request<DeleteResponse>(`/users/${userId}`, {
    method: "DELETE",
  });
}

// Plans & subscriptions
export function getPlans() {
  return request<PlanResponse[]>("/plans");
}

export function getMySubscription() {
  return request<SubscriptionResponse>("/subscriptions/me");
}

export function subscribeToPlan(planSlug: string) {
  return request<SubscriptionResponse>("/subscriptions/subscribe", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ planSlug }),
  });
}

export function cancelSubscription() {
  return request<SubscriptionResponse>("/subscriptions/cancel", {
    method: "POST",
  });
}

export function getStripeConfig() {
  return request<StripeConfigResponse>("/subscriptions/stripe/config");
}

export function createCheckoutSession(planSlug: string) {
  return request<CheckoutResponse>("/subscriptions/checkout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ planSlug }),
  });
}

export function createBillingPortalSession() {
  return request<BillingPortalResponse>("/subscriptions/portal", {
    method: "POST",
  });
}

export function syncSubscription() {
  return request<SubscriptionResponse>("/subscriptions/sync", {
    method: "POST",
  });
}

// Website clone
export function cloneWebsitesBatch(data: CloneBatchRequest) {
  return request<CloneBatchResponse>("/clone/batch", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export async function cloneWebsitesBatchStream(
  data: CloneBatchRequest,
  onEvent: (event: CloneStreamEvent) => void,
): Promise<CloneBatchResponse> {
  const res = await fetch(`${getApiBase()}/clone/batch/stream`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  if (res.status === 401 && unauthorizedHandler) {
    unauthorizedHandler();
  }

  if (!res.ok) {
    throw new ApiClientError(await parseError(res), res.status);
  }

  return readCloneEventStream(res, onEvent);
}

// Background clone jobs: the clone keeps running on the server when the page
// is refreshed; the page re-attaches with getActiveCloneJob + streamCloneJob.
export function startCloneJob(data: CloneBatchRequest) {
  return request<CloneJobSummary & { ok: boolean }>("/clone/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function getActiveCloneJob() {
  return request<{ job: CloneJobSummary | null }>("/clone/jobs/active");
}

export function dismissCloneJob(jobId: string) {
  return request<{ ok: boolean }>(`/clone/jobs/${encodeURIComponent(jobId)}`, {
    method: "DELETE",
  });
}

/** Attach to a job: replays what already happened, then streams live events. */
export async function streamCloneJob(
  jobId: string,
  onEvent: (event: CloneStreamEvent) => void,
  signal?: AbortSignal,
): Promise<CloneBatchResponse> {
  const res = await fetch(`${getApiBase()}/clone/jobs/${encodeURIComponent(jobId)}/events`, {
    credentials: "include",
    signal,
  });

  if (res.status === 401 && unauthorizedHandler) {
    unauthorizedHandler();
  }
  if (!res.ok) {
    throw new ApiClientError(await parseError(res), res.status);
  }

  return readCloneEventStream(res, onEvent);
}

async function readCloneEventStream(
  res: Response,
  onEvent: (event: CloneStreamEvent) => void,
): Promise<CloneBatchResponse> {
  const reader = res.body?.getReader();
  if (!reader) {
    throw new ApiClientError("No response stream", 500);
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: CloneBatchResponse | null = null;

  /** Yield to the UI without stalling when the tab is backgrounded (rAF is paused). */
  const yieldToUi = () =>
    new Promise<void>((resolve) => {
      if (typeof document !== "undefined" && document.visibilityState === "hidden") {
        // Keep the SSE reader moving so the clone stream does not back up.
        queueMicrotask(() => resolve());
        return;
      }
      requestAnimationFrame(() => resolve());
    });

  const handleParsed = async (event: CloneStreamEvent) => {
    await onEvent(event);
    if (event.type === "batch_complete") {
      finalResult = event.data;
    }
    if (event.type === "error") {
      throw new ApiClientError(event.detail, 500);
    }
    if (
      event.type === "site_complete" ||
      event.type === "site_progress" ||
      event.type === "site_start"
    ) {
      await yieldToUi();
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (value) {
      buffer += decoder.decode(value, { stream: true });
      const parsed = parseSseBuffer(buffer);
      buffer = parsed.rest;
      for (const raw of parsed.events) {
        await handleParsed(raw as CloneStreamEvent);
      }
    }
    if (done) break;
  }

  buffer += decoder.decode();
  if (buffer.trim()) {
    const parsed = parseSseBuffer(`${buffer}\n\n`);
    for (const raw of parsed.events) {
      await handleParsed(raw as CloneStreamEvent);
    }
  }

  if (!finalResult) {
    // 502: connection dropped before the end (callers may reconnect).
    throw new ApiClientError("The server stopped before the clone finished. It may have restarted or run out of memory.", 502);
  }

  return finalResult;
}

async function fetchAuthenticatedBlob(path: string, init?: RequestInit): Promise<Blob> {
  const headers = new Headers(init?.headers);
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${getApiBase()}${path}`, {
    credentials: "include",
    ...init,
    headers,
  });

  if (res.status === 401 && unauthorizedHandler) {
    unauthorizedHandler();
  }

  if (!res.ok) {
    throw new ApiClientError(await parseError(res), res.status);
  }

  return res.blob();
}

function saveBlobAsFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function cloneZipFilename(hostnames: string[]) {
  if (hostnames.length === 1) {
    return `${hostnames[0].replace(/[^\w.-]/g, "_")}.zip`;
  }
  return "clone-batch.zip";
}

export async function downloadCloneZip(hostnames: string[]) {
  if (!hostnames.length) {
    throw new ApiClientError("No sites to download", 400);
  }

  const isBatch = hostnames.length > 1;
  const blob = await fetchAuthenticatedBlob(
    isBatch
      ? "/clone/download"
      : `/clone/download?hostname=${encodeURIComponent(hostnames[0])}`,
    isBatch
      ? {
          method: "POST",
          body: JSON.stringify({ hostnames }),
        }
      : undefined,
  );

  saveBlobAsFile(blob, cloneZipFilename(hostnames));
}

/** URL that previews a cloned site, e.g. `/preview/example.com/index.html`. */
export function clonePreviewUrl(hostname: string) {
  const base = getApiBase();
  // The gateway maps /preview/ to the API; a direct API URL has no such alias.
  const root = base ? `${base}/clone/preview` : "/preview";
  return `${root}/${encodeURIComponent(hostname)}/index.html`;
}

/** Open a cloned site in a new tab (authenticated by the session cookie). */
export function openClonePreview(hostname: string) {
  window.open(clonePreviewUrl(hostname), "_blank", "noopener");
}

// Cloaking checker
export function scanCloaking(
  url: string,
  options?: { userAgent?: string; referrer?: string; js?: string },
) {
  const params = new URLSearchParams({ url });
  if (options?.userAgent) params.set("user_agent", options.userAgent);
  if (options?.referrer) params.set("referrer", options.referrer);
  if (options?.js) params.set("js", options.js);
  return request<CloakingScanResponse>(`/cloaking/scan?${params.toString()}`);
}

// AMP checker
export function listAmpSites() {
  return request<AmpSitesResponse>("/amp/sites");
}

export function processAmpSites(body: AmpProcessRequest) {
  return request<AmpProcessResponse>("/amp/process", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function validateAmpHtml(html: string) {
  return request<AmpValidationResult>("/amp/validate/html", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ html }),
  });
}

function ampZipFilename(hostnames: string[]): string {
  if (hostnames.length === 1) {
    const safe = hostnames[0].replace(/[^\w.-]/g, "_");
    return `amp-${safe}.zip`;
  }
  return "amp-batch.zip";
}

export async function downloadAmpZip(hostnames: string[]) {
  if (!hostnames.length) {
    throw new ApiClientError("No sites to download", 400);
  }

  const isBatch = hostnames.length > 1;
  const blob = await fetchAuthenticatedBlob(
    isBatch ? "/amp/download" : `/amp/download?hostname=${encodeURIComponent(hostnames[0])}`,
    isBatch
      ? {
          method: "POST",
          body: JSON.stringify({ hostnames }),
        }
      : undefined,
  );

  saveBlobAsFile(blob, ampZipFilename(hostnames));
}

export function inspectAmpUpload(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  return request<AmpInspectUploadResponse>("/amp/inspect", {
    method: "POST",
    body: formData,
  });
}

export function uploadAmpFile(
  file: File,
  options: { fix?: boolean; validate?: boolean } = {},
) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("fix", String(options.fix ?? true));
  formData.append("validate", String(options.validate ?? true));
  return request<AmpUploadResponse>("/amp/upload", {
    method: "POST",
    body: formData,
  });
}

export async function downloadAmpUploadZip(
  sessionId: string,
  hostnames: string[] = [],
) {
  const isBatch = hostnames.length !== 1;
  const blob = await fetchAuthenticatedBlob(
    isBatch
      ? "/amp/download/upload"
      : `/amp/download/upload?session_id=${encodeURIComponent(sessionId)}&hostname=${encodeURIComponent(hostnames[0])}`,
    isBatch
      ? {
          method: "POST",
          body: JSON.stringify({ sessionId, hostnames }),
        }
      : undefined,
  );

  const filename =
    hostnames.length === 1
      ? `amp-${hostnames[0].replace(/[^\w.-]/g, "_")}.zip`
      : "amp-batch.zip";
  saveBlobAsFile(blob, filename);
}

/** Open the converted AMP page of an upload in a new tab. */
export function openAmpPreview(sessionId: string, hostname: string) {
  const base = getApiBase();
  const root = base ? `${base}/amp/preview` : "/preview/amp";
  window.open(
    `${root}/${encodeURIComponent(sessionId)}/${encodeURIComponent(hostname)}/index.html`,
    "_blank",
    "noopener",
  );
}

// IP checker
export function checkIp(ip: string) {
  return request<IpCheckResponse>("/ip/check?ip=" + encodeURIComponent(ip));
}

export function checkIpLocations(ips: string[]) {
  return request<IpCheckResponse>("/ip", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ips }),
  });
}

export { ApiClientError };
