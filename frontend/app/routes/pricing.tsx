import type { Route } from "./+types/pricing";
import { PricingPageRoute } from "~/components/subscription/pricing-page";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Plans - SEO Toolkit" },
    { name: "description", content: "Choose a subscription plan to unlock SEO tools" },
  ];
}

export default function Pricing() {
  return <PricingPageRoute />;
}
