export interface UserResponse {
  id: number;
  email: string;
  fullName: string | null;
  authProvider: string;
  role: string;
  createdAt: string | null;
}

export interface UserDetailResponse extends UserResponse {
  isActive: boolean;
}

export interface UserCreate {
  email: string;
  password: string;
  fullName?: string;
  role?: string;
}

export interface UserUpdate {
  fullName?: string;
  role?: string;
  isActive?: boolean;
  password?: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  confirmPassword: string;
  fullName?: string;
}

export interface LoginResponse {
  expiresIn: number;
  expiresAt: string;
  user: UserResponse;
}

export interface MeResponse {
  user: UserResponse | null;
  subscription: SubscriptionResponse | null;
}

export interface PlanResponse {
  slug: string;
  name: string;
  description: string | null;
  priceCents: number;
  billingInterval: string;
  tools: string[];
  sortOrder: number;
}

export interface SubscriptionResponse {
  planSlug: string;
  planName: string;
  status: string;
  startedAt: string | null;
  expiresAt: string | null;
  cancelledAt: string | null;
  accessibleTools: string[];
  stripeManaged: boolean;
}

export interface HealthResponse {
  ready: boolean;
  backend: string;
  persistent: boolean;
  environment: string;
  message: string | null;
}

export interface UrlCreate {
  original_url: string;
  expiresAt?: string;
  isActive?: boolean;
}

export interface UrlUpdate {
  isActive?: boolean;
  expiresAt?: string | null;
}

export interface UrlShortenResponse {
  id: number;
  short_code: string;
  short_url: string;
  createdAt: string | null;
  updatedAt: string | null;
  expiresAt: string | null;
  isActive: boolean;
}

export interface UrlResponse {
  id: number;
  original_url: string;
  short_code: string;
  short_url: string;
  clicks: number;
  createdAt: string | null;
  updatedAt: string | null;
  expiresAt: string | null;
  isActive: boolean;
}

export interface CountryClickCount {
  country_code: string;
  count: number;
}

export interface StatsResponse {
  total_links: number;
  total_clicks: number;
  active_links: number;
  inactive_links: number;
  expired_links: number;
  clicks_by_country: CountryClickCount[];
}

export interface DeleteResponse {
  message: string;
}

export interface QRResponse {
  id: number;
  content: string;
  image_path: string;
  downloads: number;
  createdAt: string | null;
}

export interface QRAnalyticsResponse {
  id: number;
  qr_id: number;
  ip: string | null;
  country: string | null;
  createdAt: string | null;
}

export interface StripeConfigResponse {
  enabled: boolean;
  publishableKey: string;
}

export interface CheckoutResponse {
  checkoutUrl: string;
}

export interface BillingPortalResponse {
  portalUrl: string;
}

export interface ApiError {
  detail: string | { msg: string }[];
}
