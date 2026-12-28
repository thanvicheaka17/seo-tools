import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router";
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
import { PLAN_FEATURES } from "~/lib/plan-features";
import { TOOLS } from "~/lib/tools";
import type { PlanResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { ProtectedRoute } from "~/components/protected-route";
import { useToast } from "~/components/toast";
import { Badge } from "~/components/ui/badge";
import { Button } from "~/components/ui/button";
import { PlansSkeleton } from "~/components/ui/skeleton";

function formatPrice(cents: number) {
  return `$${(cents / 100).toFixed(cents % 100 ? 2 : 0)}`;
}

function Feature({ children }: { children: ReactNode }) {
  return (
    <li className="flex gap-3">
      <svg
        viewBox="0 0 20 20"
        fill="none"
        stroke="currentColor"
        strokeWidth={2}
        className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400"
        aria-hidden
      >
        <path d="M4 10.5l4 4 8-9" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span>{children}</span>
    </li>
  );
}

/** What a plan adds to the one below it, as a short checklist. */
function PlanFeatures({ plan, smallerPlan }: { plan: PlanResponse; smallerPlan?: PlanResponse }) {
  const extra = TOOLS.filter(
    (tool) => plan.tools.includes(tool.id) && !smallerPlan?.tools.includes(tool.id),
  );
  const available = extra.filter((tool) => tool.status === "active");
  const comingSoon = extra.filter((tool) => tool.status === "coming-soon");

  return (
    <>
      <ul className="space-y-3 text-sm text-foreground-muted">
        {smallerPlan && (
          <Feature>
            <span className="font-medium text-foreground">Everything in {smallerPlan.name}</span>
          </Feature>
        )}
        {available
          .flatMap((tool) => PLAN_FEATURES[tool.id] ?? [tool.name])
          .map((feature) => (
            <Feature key={feature}>{feature}</Feature>
          ))}
      </ul>
      {comingSoon.length > 0 && (
        <p className="mt-4 text-xs text-foreground-subtle">
          Coming soon: {comingSoon.map((tool) => tool.name).join(", ")}
        </p>
      )}
    </>
  );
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
      <header className="mb-10 pt-4 text-center">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">Choose your plan</h1>
        <p className="mt-3 text-foreground-muted">Start free. Upgrade when you need more tools.</p>
      </header>

      {loading && !plans.length ? (
        <PlansSkeleton />
      ) : (
        <div className="mx-auto grid max-w-3xl gap-6 md:grid-cols-2">
          {plans.map((plan, index) => {
            const isCurrent = currentPlan === plan.slug;
            const isPro = plan.slug === "pro";

            return (
              <article
                key={plan.slug}
                className={`flex flex-col rounded-2xl border bg-surface-raised p-8 ${
                  isPro ? "border-foreground shadow-lg" : "border-border"
                }`}
              >
                <div className="flex items-center justify-between gap-3">
                  <h2 className="text-lg font-semibold text-foreground">{plan.name}</h2>
                  {isCurrent ? (
                    <Badge>Current plan</Badge>
                  ) : (
                    isPro && <Badge tone="indigo">Recommended</Badge>
                  )}
                </div>
                <p className="mt-1 text-sm text-foreground-muted">{plan.description}</p>

                <p className="mt-6 flex items-baseline gap-1">
                  <span className="text-5xl font-bold tracking-tight text-foreground">
                    {formatPrice(plan.priceCents)}
                  </span>
                  <span className="text-sm text-foreground-subtle">/{plan.billingInterval}</span>
                </p>

                <div className="my-6 space-y-2">
                  {!isCurrent ? (
                    <Button
                      className="w-full"
                      variant={isPro ? "primary" : "secondary"}
                      disabled={!!busy}
                      onClick={() => void handleSubscribe(plan.slug)}
                    >
                      {busy === plan.slug
                        ? "Processing..."
                        : isPro
                          ? "Upgrade to Pro"
                          : "Switch to Free"}
                    </Button>
                  ) : isPro && user?.role !== "super_admin" ? (
                    <>
                      {subscription?.stripeManaged && (
                        <Button
                          className="w-full"
                          variant="secondary"
                          disabled={busy === "portal"}
                          onClick={() => void handleManageBilling()}
                        >
                          {busy === "portal" ? "Opening..." : "Manage billing"}
                        </Button>
                      )}
                      <Button
                        className="w-full"
                        variant="secondary"
                        disabled={busy === "cancel"}
                        onClick={() => void handleCancel()}
                      >
                        {busy === "cancel" ? "Processing..." : "Cancel subscription"}
                      </Button>
                    </>
                  ) : (
                    <Button className="w-full" variant="secondary" disabled>
                      Your current plan
                    </Button>
                  )}
                  {isCurrent && plan.priceCents > 0 && subscription?.expiresAt && (
                    <p className="pt-1 text-center text-xs text-foreground-subtle">
                      Current period ends on{" "}
                      {new Date(subscription.expiresAt).toLocaleDateString(undefined, {
                        dateStyle: "long",
                      })}
                    </p>
                  )}
                </div>

                <PlanFeatures plan={plan} smallerPlan={plans[index - 1]} />
              </article>
            );
          })}
        </div>
      )}

      {stripeEnabled && (
        <p className="mt-8 text-center text-sm text-foreground-subtle">
          Secure payment with Stripe. Cancel anytime.
        </p>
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
