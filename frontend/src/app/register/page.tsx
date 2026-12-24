"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Instagram } from "lucide-react";
import { apiFetch, setAuthSession } from "@/lib/api";
import { Button, Card, Input } from "@/components/ui";

export default function RegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loadDemoData, setLoadDemoData] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        workspace: { id: string };
      }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          workspace_name: workspaceName || undefined,
          email,
          password,
          load_demo_data: loadDemoData,
        }),
      });
      setAuthSession(res.access_token, res.workspace.id);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--bg-app)] p-4">
      <div className="w-full max-w-[400px] space-y-6">
        <div className="flex flex-col items-center text-center">
          <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent)] text-white">
            <Instagram className="h-5 w-5" />
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)]">
            Create your AutoDM workspace
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Launch your first Instagram automation in under 2 minutes
          </p>
        </div>

        <Card className="p-6">
          <form onSubmit={handleRegister} className="space-y-4">
            {error && (
              <div className="rounded-lg bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-400">
                {error}
              </div>
            )}

            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Full name</label>
              <Input
                placeholder="Avery Lin"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--text-secondary)]">
                Workspace / Brand name
              </label>
              <Input
                placeholder="Studio Velvet"
                value={workspaceName}
                onChange={(e) => setWorkspaceName(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Work email</label>
              <Input
                type="email"
                placeholder="you@studio.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Password</label>
              <Input
                type="password"
                placeholder="Min 8 characters"
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <label className="flex items-start gap-2.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 cursor-pointer">
              <input
                type="checkbox"
                checked={loadDemoData}
                onChange={(e) => setLoadDemoData(e.target.checked)}
                className="mt-0.5 accent-[var(--accent)]"
              />
              <div>
                <p className="text-xs font-medium text-[var(--text-primary)]">
                  Start with Demo Mode sample data
                </p>
                <p className="text-[11px] text-[var(--text-muted)]">
                  Includes sample Comment-to-DM & Keyword workflows you can test immediately.
                </p>
              </div>
            </label>

            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? "Creating workspace..." : "Create workspace"}
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </form>
        </Card>

        <p className="text-center text-xs text-[var(--text-muted)]">
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-[var(--accent)] hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
