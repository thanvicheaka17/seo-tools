import type { Route } from "./+types/not-found";
import { NotFoundPage } from "~/components/not-found-page";

export function meta({}: Route.MetaArgs) {
  return [{ title: "Page not found - SEO Toolkit" }];
}

export function loader() {
  throw new Response("Not Found", { status: 404 });
}

export default function NotFound() {
  return <NotFoundPage />;
}
