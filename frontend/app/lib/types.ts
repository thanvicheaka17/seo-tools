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

export interface ApiError {
  detail: string | { msg: string }[];
}
