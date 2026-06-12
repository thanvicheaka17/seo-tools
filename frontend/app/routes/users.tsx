import type { Route } from "./+types/users";
import { ProtectedRoute } from "~/components/protected-route";
import { SuperAdminRoute } from "~/components/users/super-admin-route";
import { UserDashboard } from "~/components/users/user-dashboard";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Users — SEO Toolkit" },
    { name: "description", content: "Manage staff accounts and roles" },
  ];
}

export default function UsersPage() {
  return (
    <ProtectedRoute>
      <SuperAdminRoute>
        <UserDashboard />
      </SuperAdminRoute>
    </ProtectedRoute>
  );
}
