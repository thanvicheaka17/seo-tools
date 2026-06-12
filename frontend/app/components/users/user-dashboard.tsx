import { useCallback, useEffect, useState } from "react";
import { getUsers } from "~/lib/api";
import type { UserDetailResponse } from "~/lib/types";
import { AppShell } from "~/components/app-shell";
import { useToast } from "~/components/toast";
import { PageHeader } from "~/components/ui/page-header";
import { CreateUserForm } from "~/components/users/create-user-form";
import { UserTable } from "~/components/users/user-table";

export function UserDashboard() {
  const { showToast } = useToast();
  const [users, setUsers] = useState<UserDetailResponse[]>([]);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      setUsers(await getUsers());
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load users");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  return (
    <AppShell title="Users" description="Manage staff accounts and roles">
      <PageHeader
        title="User management"
        description="Create staff accounts, assign roles, and activate or deactivate users."
        loading={loading}
        onRefresh={() => void loadData()}
      />
      <CreateUserForm onCreated={loadData} />
      {loading && !users.length ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading users...</div>
      ) : (
        <UserTable users={users} onChanged={loadData} />
      )}
    </AppShell>
  );
}
