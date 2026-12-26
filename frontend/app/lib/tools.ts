import type { ToolDefinition } from "./types";

export type { ToolDefinition, ToolStatus } from "./types";

export const TOOL_CATEGORIES = {
  links: "Link Tools",
  codes: "Code Generators",
  analysis: "SEO Analysis",
  content: "Content Tools",
  admin: "Administration",
} as const;

/** Central registry - add new SEO Toolkit here and in routes.ts */
export const TOOLS: ToolDefinition[] = [
  {
    id: "links",
    name: "Link Shortener",
    description: "Short URLs with click tracking and geo stats",
    path: "/link-shortener",
    status: "active",
    category: "links",
    icon: "link",
  },
  {
    id: "qr",
    name: "QR Codes",
    description: "Generate branded QR codes with analytics",
    path: "/qr",
    status: "active",
    category: "codes",
    icon: "qr",
  },
  {
    id: "meta",
    name: "Meta Tags",
    description: "Preview and audit Open Graph & Twitter cards",
    path: "/meta",
    status: "coming-soon",
    category: "analysis",
    icon: "meta",
  },
  {
    id: "sitemap",
    name: "Sitemap Checker",
    description: "Validate sitemap structure and coverage",
    path: "/sitemap",
    status: "coming-soon",
    category: "analysis",
    icon: "sitemap",
  },
  {
    id: "keywords",
    name: "Keyword Density",
    description: "Analyze keyword frequency on any page",
    path: "/keywords",
    status: "coming-soon",
    category: "content",
    icon: "search",
  },
  {
    id: "clone",
    name: "Website Clone",
    description: "Mirror websites into static offline copies",
    path: "/clone",
    status: "active",
    category: "content",
    icon: "meta",
  },
  {
    id: "cloaking",
    name: "Cloaking Checker",
    description: "Detect SEO cloaking across bots, referrers, and JS",
    path: "/cloaking",
    status: "active",
    category: "analysis",
    icon: "search",
  },
  {
    id: "amp",
    name: "AMP Checker",
    description: "Upload HTML or ZIP archives, convert to AMP, and validate",
    path: "/amp",
    status: "active",
    category: "content",
    icon: "amp",
  },
  {
    id: "users",
    name: "Users",
    description: "Manage staff accounts and roles",
    path: "/users",
    status: "active",
    category: "admin",
    icon: "users",
    adminOnly: true,
  },
  {
    id: "ip-checker",
    name: "IP Checker",
    description: "Check IP ownership, location, and map details",
    path: "/ip-checker",
    status: "active",
    category: "analysis",
    icon: "search",
  },
];

export function getActiveTools() {
  return TOOLS.filter((t) => t.status === "active");
}

export function getToolByPath(path: string) {
  return TOOLS.find((t) => t.path === path);
}