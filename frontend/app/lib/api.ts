import { getApiBase } from "./config";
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
  StatsResponse,
  UrlCreate,
  UrlResponse,
  UrlShortenResponse,
  UrlUpdate,
  UserCreate,
  UserDetailResponse,
  UserUpdate,
  StripeConfigResponse,
  CheckoutResponse,
  BillingPortalResponse,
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
  const res = await fetch(`${getApiBase()}${path}`, {
    credentials: "include",
    ...init,
  });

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

// Auth — JWT stored in httpOnly cookie by the API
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

export function getMe() {
  return request<MeResponse>("/auth/me");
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

// Users (super admin)
export function getUsers() {
  return request<UserDetailResponse[]>("/users");
}

export function createUser(data: UserCreate) {
  return request<UserDetailResponse>("/users", {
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

export { ApiClientError };
