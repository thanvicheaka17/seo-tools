import { useCallback, useEffect, useState } from "react";
import type { Route } from "./+types/users";
import { getUsers } from "~/lib/api";
import type { UserDetailResponse } from "~/lib/types";
import { ProtectedRoute } from "~/components/protected-route";
import { SuperAdminRoute } from "~/components/users/super-admin-route";
import { CreateUserModal } from "~/components/users/create-user-form";
import { UserTable } from "~/components/users/user-table";
import { AppShell } from "~/components/app-shell";
import { useToast } from "~/components/toast";
import { Button } from "~/components/ui/button";
import { PageHeader } from "~/components/ui/page-header";
import { ToolIcon } from "~/components/ui/icons";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Users - SEO Toolkit" },
    { name: "description", content: "Manage staff accounts and roles" },
  ];
}

export default function UsersPage() {
  const { showToast } = useToast();
  const [users, setUsers] = useState<UserDetailResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      setUsers(await getUsers());
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load users", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  return (
    <ProtectedRoute>
      <SuperAdminRoute>
        <AppShell title="Users" description="Manage staff accounts and roles">
          <PageHeader
            title="Users"
            description="Create staff accounts, assign roles, and activate or deactivate users."
            loading={loading}
            onRefresh={() => void loadData()}
            actions={
              <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
                <ToolIcon name="users" className="h-4 w-4" />
                Create user
              </Button>
            }
          />

          <CreateUserModal
            open={createOpen}
            onClose={() => setCreateOpen(false)}
            onCreated={loadData}
          />

          {loading && !users.length ? (
            <div className="mb-6 py-12 text-center text-sm text-foreground-muted">
              Loading users...
            </div>
          ) : (
            <UserTable users={users} onChanged={loadData} />
          )}
        </AppShell>
      </SuperAdminRoute>
    </ProtectedRoute>
  );
}
