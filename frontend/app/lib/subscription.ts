import type { SubscriptionResponse } from "~/lib/types";

export function canAccessTool(
  toolId: string,
  subscription: SubscriptionResponse | null,
  role: string | undefined,
): boolean {
  if (role === "super_admin") return true;
  if (!subscription) return false;
  return subscription.accessibleTools.includes(toolId);
}

export function hasProPlan(subscription: SubscriptionResponse | null, role: string | undefined): boolean {
  if (role === "super_admin") return true;
  return subscription?.planSlug === "pro" && subscription.status === "active";
}
