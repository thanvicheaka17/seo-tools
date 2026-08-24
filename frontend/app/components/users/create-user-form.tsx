import { useEffect, useState, type FormEvent } from "react";
import { createUser, updateUser } from "~/lib/api";
import type { UserDetailResponse } from "~/lib/types";
import { useToast } from "../toast";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Modal } from "../ui/modal";

interface CreateUserModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: () => Promise<void>;
}

export function CreateUserModal({ open, onClose, onCreated }: CreateUserModalProps) {
  const { showToast } = useToast();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("staff");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) {
      setEmail("");
      setPassword("");
      setFullName("");
      setRole("staff");
      setSubmitting(false);
    }
  }, [open]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await createUser({
        email: email.trim(),
        password,
        fullName: fullName.trim() || undefined,
        role,
      });
      showToast("User account created", "success");
      onClose();
      await onCreated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create user", "error");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Create user"
      description="Add a staff account with email and password sign-in."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="user@example.com"
          autoFocus
        />
        <Input
          label="Password"
          type="password"
          required
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Min. 8 characters"
        />
        <Input
          label="Full name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          placeholder="Optional"
        />
        <label className="block text-sm">
          <span className="mb-1.5 block font-medium text-foreground">Role</span>
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-sm text-foreground outline-none focus:border-foreground focus:ring-1 focus:ring-foreground/20"
          >
            <option value="staff">Staff</option>
            <option value="super_admin">Super Admin</option>
          </select>
        </label>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={submitting}>
            {submitting ? "Creating..." : "Create user"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

interface EditUserModalProps {
  user: UserDetailResponse | null;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

export function EditUserModal({ user, onClose, onSaved }: EditUserModalProps) {
  const { showToast } = useToast();
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("staff");
  const [password, setPassword] = useState("");
  const [isActive, setIsActive] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const open = user !== null;

  useEffect(() => {
    if (!user) {
      setFullName("");
      setRole("staff");
      setPassword("");
      setIsActive(true);
      setSubmitting(false);
      return;
    }
    setFullName(user.fullName ?? "");
    setRole(user.role);
    setPassword("");
    setIsActive(user.isActive);
  }, [user]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!user) return;

    setSubmitting(true);
    try {
      const payload: {
        fullName: string;
        role: string;
        isActive: boolean;
        password?: string;
      } = {
        fullName: fullName.trim(),
        role,
        isActive,
      };
      if (password.trim()) {
        payload.password = password;
      }
      await updateUser(user.id, payload);
      showToast(`Updated ${user.email}`, "success");
      onClose();
      await onSaved();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to update user", "error");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Edit user"
      description={user ? `Update account settings for ${user.email}` : undefined}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Email"
          type="email"
          value={user?.email ?? ""}
          readOnly
          disabled
        />
        <Input
          label="Full name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          placeholder="Optional"
          autoFocus
        />
        <label className="block text-sm">
          <span className="mb-1.5 block font-medium text-foreground">Role</span>
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface-raised px-3 py-2 text-sm text-foreground outline-none focus:border-foreground focus:ring-1 focus:ring-foreground/20"
          >
            <option value="staff">Staff</option>
            <option value="super_admin">Super Admin</option>
          </select>
        </label>
        <Input
          label="New password"
          type="password"
          minLength={8}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Leave blank to keep current"
        />
        <label className="flex cursor-pointer items-center gap-2 text-sm text-foreground">
          <input
            type="checkbox"
            checked={isActive}
            onChange={(e) => setIsActive(e.target.checked)}
            className="h-4 w-4 rounded border-border text-brand focus:ring-foreground"
          />
          Account is active
        </label>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={submitting}>
            {submitting ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
