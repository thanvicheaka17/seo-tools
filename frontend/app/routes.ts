import { type RouteConfig, index, route } from "@react-router/dev/routes";

export default [
  index("routes/home.tsx"),
  route("qr", "routes/qr.tsx"),
  route("login", "routes/login.tsx"),
  route("register", "routes/register.tsx"),
  route("pricing", "routes/pricing.tsx"),
  route("users", "routes/users.tsx"),
] satisfies RouteConfig;
