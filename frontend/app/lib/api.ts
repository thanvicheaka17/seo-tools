import { getApiBase } from "./config";
import type {
  DeleteResponse,
  HealthResponse,
  QRAnalyticsResponse,
  QRResponse,
  StatsResponse,
  UrlCreate,
  UrlResponse,
  UrlShortenResponse,
  UrlUpdate,
} from "./types";

class ApiClientError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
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
  const res = await fetch(`${getApiBase()}${path}`, init);
  if (!res.ok) {
    throw new ApiClientError(await parseError(res), res.status);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

// System
export function getHealth() {
  return request<HealthResponse>("/health");
}

// URL Shortener
export function shortenUrl(data: UrlCreate) {
  return request<UrlShortenResponse>("/shorten", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function getAllUrls() {
  return request<UrlResponse[]>("/all");
}

export function getStats(shortCode?: string) {
  const query = shortCode ? `?short_code=${encodeURIComponent(shortCode)}` : "";
  return request<StatsResponse>(`/stats${query}`);
}

export function updateUrl(shortCode: string, data: UrlUpdate) {
  return request<UrlResponse>(`/${encodeURIComponent(shortCode)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function deleteUrl(shortCode: string) {
  return request<DeleteResponse>(`/${encodeURIComponent(shortCode)}`, {
    method: "DELETE",
  });
}

// QR Generator
export function createQr(formData: FormData) {
  return request<QRResponse>("/qr", {
    method: "POST",
    body: formData,
  });
}

export function getAllQrCodes() {
  return request<QRResponse[]>("/qr");
}

export function deleteQr(qrId: number) {
  return request<DeleteResponse>(`/qr/${qrId}`, {
    method: "DELETE",
  });
}

export function getQrAnalytics(qrId: number) {
  return request<QRAnalyticsResponse[]>(`/qr/${qrId}/analytics`);
}

export function getQrDownloadUrl(qrId: number) {
  return `${getApiBase()}/qr/${qrId}/download`;
}

export { ApiClientError };
