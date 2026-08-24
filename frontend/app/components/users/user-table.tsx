import { useMemo, useState } from "react";
import { deactivateUser, updateUser } from "~/lib/api";
import type { UserDetailResponse } from "~/lib/types";
import { useConfirm } from "~/components/confirm-dialog";
import { EditUserModal } from "~/components/users/create-user-form";
import { useToast } from "~/components/toast";
import { Badge } from "~/components/ui/badge";
import { Button } from "~/components/ui/button";
import { EmptyState } from "~/components/ui/empty-state";
import { Input } from "~/components/ui/input";

interface UserTableProps {
  users: UserDetailResponse[];
  onChanged: () => Promise<void>;
}

export function UserTable({ users, onChanged }: UserTableProps) {
  const { showToast } = useToast();
  const confirm = useConfirm();
  const [search, setSearch] = useState("");
  const [editingUser, setEditingUser] = useState<UserDetailResponse | null>(null);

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
      showToast(user.isActive ? "User deactivated" : "User activated", "success");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Update failed", "error");
    }
  }

  async function handleDeactivate(userId: number, email: string) {
    const confirmed = await confirm({
      title: "Deactivate user",
      message: `Deactivate ${email}? They will no longer be able to sign in.`,
      confirmLabel: "Deactivate", 
      variant: "danger",
    });
    if (!confirmed) return;
    try {
      await deactivateUser(userId);
      showToast("User deactivated", "success");
      await onChanged();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Deactivate failed", "error");
    }
  }

  return (
    <>
      <EditUserModal
        user={editingUser}
        onClose={() => setEditingUser(null)}
        onSaved={onChanged}
      />
      <section className="mb-6 overflow-hidden rounded-lg border border-border bg-surface-raised">
        <div className="flex flex-col gap-4 border-b border-border px-4 py-4 sm:items-end sm:px-5">
          <div className="flex gap-2">
            <Input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter..."
              className="min-w-[160px] py-2 sm:min-w-[200px]"
            />
            <Button size="sm" onClick={() => setSearch("")}>
              Clear
            </Button>
          </div>
        </div>

        {!filtered.length ? (
          <EmptyState message="No users found" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead>
                <tr className="border-t border-border bg-surface-inset text-xs uppercase tracking-wide text-foreground-subtle">
                  <th className="px-5 py-3 font-medium">User</th>
                  <th className="px-5 py-3 font-medium">Role</th>
                  <th className="px-5 py-3 font-medium">Joined</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((user) => (
                  <tr key={user.id} className="border-t border-border transition hover:bg-surface-overlay/50">
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand text-xs font-semibold text-brand-contrast">
                          {user.email.charAt(0).toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <p className="font-medium text-foreground">{user.email}</p>
                          {user.fullName && (
                            <p className="text-xs text-foreground-muted">{user.fullName}</p>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <RoleBadge role={user.role} />
                    </td>
                    <td className="px-5 py-4 text-foreground-muted">{fmtDate(user.createdAt)}</td>
                    <td className="px-5 py-4">
                      <Badge tone={user.isActive ? "green" : "red"}>
                        {user.isActive ? "Active" : "Inactive"}
                      </Badge>
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex flex-wrap gap-1.5">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setEditingUser(user)}
                        >
                          Edit
                        </Button>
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
    </>
  );
}

function fmtDate(val: string | null) {
  if (!val) return "-";
  return new Date(val).toLocaleDateString();
}

function RoleBadge({ role }: { role: string }) {
  if (role === "super_admin") {
    return <Badge tone="indigo">Super Admin</Badge>;
  }
  return <Badge tone="slate">Staff</Badge>;
}
