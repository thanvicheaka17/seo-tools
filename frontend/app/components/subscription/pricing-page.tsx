import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import {
  cancelSubscription,
  createBillingPortalSession,
  createCheckoutSession,
  getPlans,
  getStripeConfig,
  subscribeToPlan,
  syncSubscription,
} from "~/lib/api";
import { useAuth } from "~/lib/auth-context";
import type { PlanResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { ProtectedRoute } from "~/components/protected-route";
import { useToast } from "~/components/toast";
import { Badge } from "~/components/ui/badge";
import { Button } from "~/components/ui/button";
import { PageHeader } from "~/components/ui/page-header";

function formatPrice(cents: number) {
  if (cents === 0) return "Free";
  return `$${(cents / 100).toFixed(0)}`;
}

export function PricingPage() {
  const { showToast } = useToast();
  const { subscription, refresh, user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [plans, setPlans] = useState<PlanResponse[]>([]);
  const [stripeEnabled, setStripeEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const checkoutSyncStarted = useRef(false);

  const loadPlans = useCallback(async () => {
    setLoading(true);
    try {
      const [planList, stripeConfig] = await Promise.all([getPlans(), getStripeConfig()]);
      setPlans(planList);
      setStripeEnabled(stripeConfig.enabled);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load plans");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadPlans();
  }, [loadPlans]);

  useEffect(() => {
    if (searchParams.get("success") === "1") {
      // The effect can re-run before the query param is cleared; sync only once.
      if (checkoutSyncStarted.current) return;
      checkoutSyncStarted.current = true;
      void (async () => {
        try {
          await syncSubscription();
          await refresh();
        } catch (err) {
          showToast(err instanceof Error ? err.message : "Could not sync subscription");
        } finally {
          setSearchParams({}, { replace: true });
        }
      })();
      return;
    }
    if (searchParams.get("cancelled") === "1") {
      showToast("Checkout cancelled");
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams, showToast, refresh]);

  async function handleSubscribe(slug: string) {
    setBusy(slug);
    try {
      if (slug === "pro" && stripeEnabled) {
        const { checkoutUrl } = await createCheckoutSession(slug);
        window.location.href = checkoutUrl;
        return;
      }
      await subscribeToPlan(slug);
      await refresh();
      showToast(slug === "pro" ? "Upgraded to Pro!" : "Plan updated");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Subscription failed");
    } finally {
      setBusy(null);
    }
  }

  async function handleManageBilling() {
    setBusy("portal");
    try {
      const { portalUrl } = await createBillingPortalSession();
      window.location.href = portalUrl;
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not open billing portal");
    } finally {
      setBusy(null);
    }
  }

  async function handleCancel() {
    setBusy("cancel");
    try {
      const updated = await cancelSubscription();
      await refresh();
      showToast(
        updated.stripeManaged
          ? "Subscription will cancel at the end of the billing period"
          : "Downgraded to Free plan",
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Cancel failed");
    } finally {
      setBusy(null);
    }
  }

  const currentPlan = subscription?.planSlug ?? "free";

  return (
    <AppShell title="Plans" description="Choose a subscription to unlock SEO tools">
      <PageHeader
        title="Subscription plans"
        description="Free includes link shortener. Pro unlocks every tool in the toolkit."
        loading={loading}
        onRefresh={() => void loadPlans()}
      />

      {loading && !plans.length ? (
        <div className="py-12 text-center text-sm text-foreground-muted">Loading plans...</div>
      ) : (
        <div className="grid gap-6 md:grid-cols-2">
          {plans.map((plan) => {
            const isCurrent = currentPlan === plan.slug;
            const isPro = plan.slug === "pro";

            return (
              <article
                key={plan.slug}
                className={`rounded-lg border p-6 ${
                  isPro
                    ? "border-foreground bg-surface-raised"
                    : "border-border bg-surface-raised"
                }`}
              >
                <div className="mb-4 flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold text-foreground">{plan.name}</h2>
                    <p className="mt-1 text-sm text-foreground-muted">{plan.description}</p>
                  </div>
                  {isCurrent && <Badge tone="indigo">Current</Badge>}
                </div>

                <p className="mb-4 text-3xl font-bold text-foreground">
                  {formatPrice(plan.priceCents)}
                  {plan.priceCents > 0 && (
                    <span className="text-base font-normal text-foreground-subtle">/{plan.billingInterval}</span>
                  )}
                </p>

                <ul className="mb-6 space-y-2 text-sm text-foreground-muted">
                  {plan.tools.map((tool) => (
                    <li key={tool} className="flex items-center gap-2 capitalize">
                      <span className="text-emerald-600 dark:text-emerald-400">✓</span>
                      {tool.replace("-", " ")}
                    </li>
                  ))}
                </ul>

                {isCurrent ? (
                  isPro && user?.role !== "super_admin" ? (
                    <div className="flex flex-wrap gap-2">
                      {subscription?.stripeManaged && (
                        <Button
                          variant="secondary"
                          disabled={busy === "portal"}
                          onClick={() => void handleManageBilling()}
                        >
                          {busy === "portal" ? "Opening..." : "Manage billing"}
                        </Button>
                      )}
                      <Button
                        variant="secondary"
                        disabled={busy === "cancel"}
                        onClick={() => void handleCancel()}
                      >
                        {busy === "cancel" ? "Processing..." : "Cancel subscription"}
                      </Button>
                    </div>
                  ) : (
                    <Button variant="secondary" disabled>
                      Active plan
                    </Button>
                  )
                ) : (
                  <Button
                    variant={isPro ? "primary" : "secondary"}
                    disabled={!!busy}
                    onClick={() => void handleSubscribe(plan.slug)}
                  >
                    {busy === plan.slug
                      ? "Processing..."
                      : isPro
                        ? stripeEnabled
                          ? "Subscribe with Stripe"
                          : "Upgrade to Pro"
                        : "Switch to Free"}
                  </Button>
                )}
              </article>
            );
          })}
        </div>
      )}
    </AppShell>
  );
}

export function PricingPageRoute() {
  return (
    <ProtectedRoute>
      <PricingPage />
    </ProtectedRoute>
  );
}
