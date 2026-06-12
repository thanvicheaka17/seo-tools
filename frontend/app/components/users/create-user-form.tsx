import { useState } from "react";
import { createUser } from "~/lib/api";
import { useToast } from "~/components/toast";
import { Button } from "~/components/ui/button";
import { CardHeader } from "~/components/ui/card";
import { Input } from "~/components/ui/input";

interface CreateUserFormProps {
  onCreated: () => Promise<void>;
}

export function CreateUserForm({ onCreated }: CreateUserFormProps) {
  const { showToast } = useToast();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("staff");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await createUser({
        email,
        password,
        fullName: fullName || undefined,
        role,
      });
      showToast("User created");
      setEmail("");
      setPassword("");
      setFullName("");
      setRole("staff");
      await onCreated();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to create user");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mb-6 rounded-xl border border-slate-800/80 bg-slate-900/40 p-5">
      <CardHeader title="Add user" description="Create a staff account with email and password." />
      <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 grid gap-4 sm:grid-cols-2">
        <Input
          label="Email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="user@example.com"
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
          <span className="mb-1.5 block text-slate-400">Role</span>
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded-lg border border-slate-700/80 bg-slate-950/60 px-3 py-2 text-sm text-slate-200 outline-none focus:border-indigo-500/50 focus:ring-2 focus:ring-indigo-500/20"
          >
            <option value="staff">Staff</option>
            <option value="super_admin">Super Admin</option>
          </select>
        </label>
        <div className="sm:col-span-2">
          <Button type="submit" variant="primary" disabled={submitting}>
            {submitting ? "Creating..." : "Create user"}
          </Button>
        </div>
      </form>
    </section>
  );
}
