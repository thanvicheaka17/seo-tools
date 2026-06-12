import { useMemo, useState } from "react";
import { deactivateUser, updateUser } from "~/lib/api";
import type { UserDetailResponse } from "~/lib/types";
import { useToast } from "~/components/toast";
import { Badge } from "~/components/ui/badge";
import { Button } from "~/components/ui/button";
import { CardHeader } from "~/components/ui/card";
import { EmptyState } from "~/components/ui/empty-state";
import { Input } from "~/components/ui/input";

interface UserTableProps {
  users: UserDetailResponse[];
  onChanged: () => Promise<void>;
}

export function UserTable({ users, onChanged }: UserTableProps) {
  const { showToast } = useToast();
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return users;
    return users.filter(
      (user) =>
        user.email.toLowerCase().includes(q) ||
        (user.fullName?.toLowerCase().includes(q) ?? false),
    );
  }, [search, users]);

  async function handleToggleActive(user: UserDetailResponse) {
    try {
      await updateUser(user.id, { isActive: !user.isActive });
      showToast(user.isActive ? "User deactivated" : "User activated");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Update failed");
    }
  }

  async function handleRoleChange(user: UserDetailResponse, role: string) {
    try {
      await updateUser(user.id, { role });
      showToast("Role updated");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Update failed");
    }
  }

  async function handleDeactivate(userId: number, email: string) {
    if (!window.confirm(`Deactivate ${email}?`)) return;
    try {
      await deactivateUser(userId);
      showToast("User deactivated");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Deactivate failed");
    }
  }

  return (
    <section className="rounded-xl border border-slate-800/80 bg-slate-900/40">
      <CardHeader
        title="All users"
        description={`${users.length} account${users.length === 1 ? "" : "s"}`}
        action={
          <Input
            placeholder="Search users..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-48"
          />
        }
      />

      {!filtered.length ? (
        <EmptyState message="No users found. Try a different search or create a user." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-t border-slate-800/80 text-xs uppercase tracking-wide text-slate-500">
                <th className="px-5 py-3 font-medium">User</th>
                <th className="px-5 py-3 font-medium">Role</th>
                <th className="px-5 py-3 font-medium">Provider</th>
                <th className="px-5 py-3 font-medium">Status</th>
                <th className="px-5 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((user) => (
                <tr key={user.id} className="border-t border-slate-800/60">
                  <td className="px-5 py-4">
                    <p className="font-medium text-slate-200">{user.email}</p>
                    {user.fullName && (
                      <p className="text-xs text-slate-500">{user.fullName}</p>
                    )}
                  </td>
                  <td className="px-5 py-4">
                    <select
                      value={user.role}
                      onChange={(e) => void handleRoleChange(user, e.target.value)}
                      className="rounded-md border border-slate-700/80 bg-slate-950/60 px-2 py-1 text-xs text-slate-200"
                    >
                      <option value="staff">Staff</option>
                      <option value="super_admin">Super Admin</option>
                    </select>
                  </td>
                  <td className="px-5 py-4 capitalize text-slate-400">{user.authProvider}</td>
                  <td className="px-5 py-4">
                    <Badge tone={user.isActive ? "green" : "slate"}>
                      {user.isActive ? "Active" : "Inactive"}
                    </Badge>
                  </td>
                  <td className="px-5 py-4">
                    <div className="flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void handleToggleActive(user)}
                      >
                        {user.isActive ? "Deactivate" : "Activate"}
                      </Button>
                      {user.isActive && (
                        <Button
                          size="sm"
                          variant="danger-soft"
                          onClick={() => void handleDeactivate(user.id, user.email)}
                        >
                          Remove
                        </Button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
