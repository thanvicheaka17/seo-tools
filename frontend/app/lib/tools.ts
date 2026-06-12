export type ToolStatus = "active" | "coming-soon";

export interface ToolDefinition {
  id: string;
  name: string;
  description: string;
  path: string;
  status: ToolStatus;
  category: "links" | "codes" | "analysis" | "content" | "admin";
  icon: "link" | "qr" | "search" | "meta" | "sitemap" | "users";
  adminOnly?: boolean;
}

export const TOOL_CATEGORIES = {
  links: "Link Tools",
  codes: "Code Generators",
  analysis: "SEO Analysis",
  content: "Content Tools",
  admin: "Administration",
} as const;

/** Central registry — add new SEO Toolkit here and in routes.ts */
export const TOOLS: ToolDefinition[] = [
  {
    id: "links",
    name: "Link Shortener",
    description: "Short URLs with click tracking and geo stats",
    path: "/",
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
    id: "users",
    name: "Users",
    description: "Manage staff accounts and roles",
    path: "/users",
    status: "active",
    category: "admin",
    icon: "users",
    adminOnly: true,
  },
];

export function getActiveTools() {
  return TOOLS.filter((t) => t.status === "active");
}

export function getToolByPath(path: string) {
  return TOOLS.find((t) => t.path === path);
}
