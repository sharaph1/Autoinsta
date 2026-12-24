"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Instagram, RefreshCw, ShieldCheck, Unlink } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, Input } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { InstagramAccount } from "@/lib/types";

interface PlanItem {
  code: string;
  name: string;
  price_monthly_cents: number;
  monthly_dm_limit: number;
  max_automations: number;
  features: string[];
}

interface SubscriptionState {
  status: string;
  plan: PlanItem;
  usage: {
    dms_used: number;
    dms_limit: number;
    active_automations: number;
    max_automations: number;
    ig_accounts: number;
    max_ig_accounts: number;
  };
}

export default function SettingsPage() {
  const [igStatus, setIgStatus] = useState<{
    meta_configured: boolean;
    demo_mode: boolean;
    accounts: InstagramAccount[];
  } | null>(null);
  const [sub, setSub] = useState<SubscriptionState | null>(null);
  const [plans, setPlans] = useState<PlanItem[]>([]);
  const [demoUsername, setDemoUsername] = useState("studio.velvet");
  const [message, setMessage] = useState<string | null>(null);

  const loadAll = () => {
    apiFetch<{ meta_configured: boolean; demo_mode: boolean; accounts: InstagramAccount[] }>(
      "/instagram/status"
    ).then(setIgStatus);
    apiFetch<SubscriptionState>("/billing/subscription").then(setSub);
    apiFetch<PlanItem[]>("/billing/plans").then(setPlans);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleConnectLiveOAuth = async () => {
    const res = await apiFetch<{ configured: boolean; url: string | null; message?: string }>(
      "/instagram/connect-url"
    );
    if (res.configured && res.url) {
      window.location.href = res.url;
    } else {
      setMessage(res.message || "Meta App credentials are not configured.");
    }
  };

  const handleConnectDemo = async () => {
    await apiFetch("/instagram/demo/connect", {
      method: "POST",
      body: JSON.stringify({ username: demoUsername, name: "Demo Creator Studio" }),
    });
    setMessage("Demo Instagram account connected.");
    loadAll();
  };

  const handleDisconnect = async (id: string) => {
    await apiFetch(`/instagram/${id}/disconnect`, { method: "POST" });
    setMessage("Instagram account disconnected.");
    loadAll();
  };

  const handleRefreshToken = async (id: string) => {
    const res = await apiFetch<{ message: string }>(`/instagram/${id}/refresh`, {
      method: "POST",
    });
    setMessage(res.message);
  };

  const handleChangePlan = async (planCode: string) => {
    const res = await apiFetch<{ message: string }>("/billing/subscription/change", {
      method: "POST",
      body: JSON.stringify({ plan_code: planCode }),
    });
    setMessage(res.message);
    loadAll();
  };

  return (
    <AppShell title="Settings" subtitle="Instagram integration, Demo/Live mode & Subscription">
      <div className="space-y-6 max-w-4xl">
        {message && (
          <div className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2.5 text-xs text-[var(--text-primary)]">
            <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
            {message}
          </div>
        )}

        {/* Instagram Integration */}
        <Card className="p-6 space-y-5">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Instagram Professional Account
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                Official Meta Instagram Graph API OAuth & Webhooks (Instagram only)
              </p>
            </div>
            <Badge variant={igStatus?.meta_configured ? "success" : "warning"}>
              {igStatus?.meta_configured ? "Meta OAuth Configured" : "Demo Mode Ready"}
            </Badge>
          </div>

          {igStatus && igStatus.accounts.length > 0 ? (
            <div className="space-y-3">
              {igStatus.accounts.map((acc) => (
                <div
                  key={acc.id}
                  className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] p-4"
                >
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[var(--accent)]">
                      <Instagram className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="text-sm font-semibold text-[var(--text-primary)]">
                          @{acc.username}
                        </p>
                        <Badge variant={acc.is_demo ? "warning" : "success"}>
                          {acc.is_demo ? "Demo Account" : "Live OAuth"}
                        </Badge>
                      </div>
                      <p className="text-xs text-[var(--text-muted)]">
                        {acc.account_type} · {acc.followers_count.toLocaleString()} followers
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleRefreshToken(acc.id)}
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Refresh Token
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleDisconnect(acc.id)}
                    >
                      <Unlink className="h-3.5 w-3.5 text-rose-500" />
                      Disconnect
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-[var(--border-strong)] p-4 text-xs text-[var(--text-muted)]">
              No Instagram account connected yet. Connect via official Meta OAuth or attach a Demo
              Account below.
            </div>
          )}

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center border-t border-[var(--border-subtle)] pt-4">
            <Button onClick={handleConnectLiveOAuth} size="sm">
              <Instagram className="h-3.5 w-3.5" />
              Connect via Official Meta OAuth
            </Button>

            <div className="flex items-center gap-2">
              <Input
                value={demoUsername}
                onChange={(e) => setDemoUsername(e.target.value)}
                placeholder="demo.username"
                className="w-44 h-8 text-xs"
              />
              <Button variant="secondary" size="sm" onClick={handleConnectDemo}>
                Connect Demo Account
              </Button>
            </div>
          </div>

          <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
            OAuth access tokens are encrypted at rest with Fernet and never exposed to the browser.
          </div>
        </Card>

        {/* Subscription & Usage */}
        {sub && (
          <Card className="p-6 space-y-5">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                  Plan & Usage
                </h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Current plan: <span className="font-medium">{sub.plan.name}</span>
                </p>
              </div>
              <Badge variant="accent">{sub.status}</Badge>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="rounded-lg border border-[var(--border-subtle)] p-3.5">
                <p className="text-xs text-[var(--text-muted)]">Monthly DMs</p>
                <p className="mt-1 text-lg font-semibold text-[var(--text-primary)]">
                  {sub.usage.dms_used} / {sub.usage.dms_limit.toLocaleString()}
                </p>
              </div>
              <div className="rounded-lg border border-[var(--border-subtle)] p-3.5">
                <p className="text-xs text-[var(--text-muted)]">Active Automations</p>
                <p className="mt-1 text-lg font-semibold text-[var(--text-primary)]">
                  {sub.usage.active_automations} / {sub.usage.max_automations}
                </p>
              </div>
              <div className="rounded-lg border border-[var(--border-subtle)] p-3.5">
                <p className="text-xs text-[var(--text-muted)]">Instagram Accounts</p>
                <p className="mt-1 text-lg font-semibold text-[var(--text-primary)]">
                  {sub.usage.ig_accounts} / {sub.usage.max_ig_accounts}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 pt-2">
              {plans.map((p) => {
                const isCurrent = p.code === sub.plan.code;
                return (
                  <div
                    key={p.code}
                    className={`rounded-xl border p-4 flex flex-col justify-between ${
                      isCurrent
                        ? "border-[var(--accent)] bg-[var(--accent-soft)]/30"
                        : "border-[var(--border-subtle)]"
                    }`}
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <p className="text-sm font-semibold text-[var(--text-primary)]">{p.name}</p>
                        <span className="text-sm font-semibold text-[var(--text-primary)]">
                          ${p.price_monthly_cents / 100}/mo
                        </span>
                      </div>
                      <ul className="mt-3 space-y-1.5 text-xs text-[var(--text-secondary)]">
                        {p.features.map((f) => (
                          <li key={f}>• {f}</li>
                        ))}
                      </ul>
                    </div>
                    <Button
                      variant={isCurrent ? "secondary" : "primary"}
                      size="sm"
                      className="mt-4 w-full"
                      disabled={isCurrent}
                      onClick={() => handleChangePlan(p.code)}
                    >
                      {isCurrent ? "Current Plan" : `Switch to ${p.name}`}
                    </Button>
                  </div>
                );
              })}
            </div>
          </Card>
        )}
      </div>
    </AppShell>
  );
}
