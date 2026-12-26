import { type RouteConfig, index, route } from "@react-router/dev/routes";

export default [
  index("routes/home.tsx"),
  route("link-shortener", "routes/link-shortener.tsx"),
  route("qr", "routes/qr.tsx"),
  route("clone", "routes/clone.tsx"),
  route("cloaking", "routes/cloaking.tsx"),
  route("ip-checker", "routes/ip-checker.tsx"),
  route("amp", "routes/amp.tsx"),
  route("login", "routes/login.tsx"),
  route("register", "routes/register.tsx"),
  route("pricing", "routes/pricing.tsx"),
  route("users", "routes/users.tsx"),
  route("*", "routes/not-found.tsx"),
] satisfies RouteConfig;
