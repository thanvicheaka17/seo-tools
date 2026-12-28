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
  success: boolean;
  expires_in: number;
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

export interface ShortLinkCreate {
  original_url: string;
  expiresAt?: string;
  isActive?: boolean;
}

export interface ShortLinkUpdate {
  original_url?: string;
  isActive?: boolean;
  expiresAt?: string | null;
}

export interface ShortenLinkResponse {
  id: number;
  short_code: string;
  short_url: string;
  createdAt: string | null;
  updatedAt: string | null;
  expiresAt: string | null;
  isActive: boolean;
}

export interface ShortLinkResponse {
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

export interface LinkShortenerStatsResponse {
  total_links: number;
  total_clicks: number;
  active_links: number;
  inactive_links: number;
  expired_links: number;
  clicks_by_country: CountryClickCount[];
}

export type Counts = Record<string, number>;

export interface LinkDetailsResponse {
  code: string;
  short_url: string;
  destination_url: string;
  created_at: string | null;
  stats: {
    total_clicks: number;
    unique_clicks: number;
    human_clicks: number;
    bot_clicks: number;
    qr_scans: number;
    first_clicked_at: string | null;
    last_clicked_at: string | null;
    top_countries: Counts;
    /** Every country, for the map. */
    clicks_by_country: Counts;
    top_cities: Counts;
    devices: Counts;
    os: Counts;
    browsers: Counts;
    referrers: Counts;
    utm_breakdown: { sources: Counts; mediums: Counts; campaigns: Counts };
    clicks_by_date: { date: string; total: number; unique: number }[];
    clicks_by_hour_utc: Counts;
    /** Timezone of clicks_by_hour_local. */
    timezone: string;
    clicks_by_hour_local: Counts;
  };
}

export interface LinkClickItem {
  id: number;
  clicked_at: string | null;
  ip_address: string | null;
  country_code: string | null;
  region: string | null;
  city: string | null;
  device: string;
  os: string;
  browser: string;
  is_bot: boolean;
  referrer: string;
  utm_source: string | null;
  utm_medium: string | null;
  utm_campaign: string | null;
  user_agent: string | null;
}

export interface LinkClicksResponse {
  total: number;
  items: LinkClickItem[];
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

export interface CloneBatchRequest {
  urls: string[];
  maxPages?: number;
  pathOverrides?: Record<string, string>;
}

export interface CloneSiteResult {
  hostname: string;
  finalHostname?: string;
  outputPath: string;
  pagesVisited: number;
  filesDownloaded: number;
  percent?: number;
  downloadable?: boolean;
  error?: string;
  truncated?: boolean;
  maxPages?: number;
  elapsedSeconds?: number;
}

export interface CloneBatchResponse {
  ok: boolean;
  parallel: boolean;
  maxConcurrent: number;
  domains: number;
  results: CloneSiteResult[];
  totalPagesVisited: number;
  totalFilesDownloaded: number;
  grouping: {
    inputUrlsAfterDedupe: number;
    distinctSiteGroups: number;
    groups: Array<{
      siteKey: string;
      urlCountInGroup: number;
      seeds: string[];
    }>;
    multiProcess: boolean;
    note: string;
  };
  totalElapsedSeconds?: number;
}

export type CloneSiteStatus = "waiting" | "running" | "complete" | "error";

export interface CloneSiteProgress {
  hostname: string;
  /** Folder hostname after a cross-host seed redirect (when different from hostname). */
  finalHostname?: string;
  status: CloneSiteStatus;
  pagesVisited: number;
  filesDownloaded: number;
  percent?: number;
  downloadable?: boolean;
  error?: string;
  truncated?: boolean;
  maxPages?: number;
  startedAt?: number;
  completedAt?: number;
  durationMs?: number;
}

export type CloneStreamEvent = (
  | { type: "batch_start"; hostnames: string[]; total: number; maxConcurrent: number }
  | { type: "site_start"; hostname: string; percent?: number }
  | { type: "site_progress"; hostname: string; pagesVisited: number; filesDownloaded: number; percent: number }
  | { type: "site_complete"; hostname: string; result: CloneSiteResult }
  | { type: "batch_complete"; data: CloneBatchResponse }
  | { type: "error"; detail: string }
) & {
  /** Server time (epoch ms) the event happened; set on background-job streams. */
  ts?: number;
};

/** A background clone job (survives page refresh). */
export interface CloneJobSummary {
  jobId: string;
  hostnames: string[];
  /** Epoch ms. */
  createdAt: number;
  finishedAt: number | null;
  done: boolean;
}

export interface CloakingScanResponse {
  url: string;
  config: {
    userAgent: string[];
    referrer: string[];
    js: string[];
  };
  summary: {
    status: string;
    confidence: number;
    risk: string;
  };
  results: Array<{
    test: string;
    similarity: number;
    status: string;
    reason: string;
  }>;
}

export interface AmpSiteInfo {
  hostname: string;
  hasIndex: boolean;
  sizeBytes: number;
  ampFixed: boolean;
  ampSizeBytes: number | null;
}

export interface AmpSitesResponse {
  sites: AmpSiteInfo[];
}

export interface AmpValidationIssue {
  line: number | null;
  col: number | null;
  code: string;
  message: string;
  severity: string;
}

export interface AmpFixResult {
  hostname: string;
  outputPath: string;
  assetsCopied: number;
  assetsMissing: number;
  htmlSizeBytes: number;
}

export interface AmpValidationResult {
  hostname?: string;
  status: string;
  message?: string;
  errors: AmpValidationIssue[];
  warnings: AmpValidationIssue[];
  errorCount: number;
  warningCount: number;
  fileSizeBytes?: number;
  ignoredCssCount?: number;
}

export interface AmpProcessRequest {
  hostnames: string[];
  fix?: boolean;
  validate?: boolean;
}

export interface AmpSiteProcessResult {
  hostname: string;
  fix?: AmpFixResult;
  validation?: AmpValidationResult;
  error?: string;
}

export interface AmpProcessResponse {
  ok: boolean;
  total: number;
  passed: number;
  failed: number;
  results: AmpSiteProcessResult[];
}

export interface AmpUploadResponse extends AmpProcessResponse {
  sessionId: string;
  filename?: string;
  fileType?: string;
}

export interface AmpInspectUploadResponse {
  filename: string;
  fileType: "html" | "zip";
  sites: string[];
  totalBytes: number;
}

export type AmpRunResult =
  | { mode: "upload"; data: AmpUploadResponse }
  | { mode: "html"; data: AmpValidationResult };

export type AmpFormAction = "fix-validate" | "fix" | "validate";

export type AmpInputMode = "upload" | "paste";

export interface CloneFormValues {
  urls: string[];
}

export type CloneView = "form" | "running";

export interface SiteUrlGroup {
  hostname: string;
  urls: string[];
}

export type Theme = "light" | "dark";

export type ToolStatus = "active" | "coming-soon";

export interface ToolDefinition {
  id: string;
  name: string;
  description: string;
  path: string;
  status: ToolStatus;
  category: "links" | "codes" | "analysis" | "content" | "admin";
  icon: "link" | "qr" | "search" | "meta" | "sitemap" | "users" | "amp";
  adminOnly?: boolean;
}

export interface QrPreviewOptions {
  content: string;
  fillColor: string;
  backColor: string;
  logoUrl?: string | null;
  size?: number;
}

export interface AuthContextValue {
  user: UserResponse | null;
  subscription: SubscriptionResponse | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  canAccessTool: (toolId: string) => boolean;
}

export interface IpAddressLocation {
  ip: string;
  success?: boolean;
  type?: string;
  country?: string;
  country_code?: string | null;
  flag?: string | null;
  region?: string;
  city?: string;
  continent?: string;
  latitude?: number | null;
  longitude?: number | null;
  timezone?: string;
  org?: string;
  isp?: string;
  error?: string;
}

export interface IpCheckResponse {
  count: number;
  results: IpAddressLocation[];
}
