"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  Instagram,
  MessageSquare,
  Plus,
  Send,
  UserCheck,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { AnalyticsOverview } from "@/lib/types";

export default function DashboardPage() {
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<AnalyticsOverview>("/analytics/overview?period=14d")
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load overview"))
      .finally(() => setLoading(false));
  }, []);

  const kpis = data
    ? [
        {
          label: "Total DMs Sent",
          value: data.kpis.total_dms_sent.toLocaleString(),
          icon: Send,
          hint: "Automated & manual",
        },
        {
          label: "Conversations",
          value: data.kpis.conversations_initiated.toLocaleString(),
          icon: MessageSquare,
          hint: "Initiated via IG",
        },
        {
          label: "Leads Captured",
          value: data.kpis.leads_captured.toLocaleString(),
          icon: UserCheck,
          hint: "Qualified contacts",
        },
        {
          label: "Active Automations",
          value: data.kpis.active_automations.toString(),
          icon: Zap,
          hint: "Listening to webhooks",
        },
        {
          label: "Success Rate",
          value: `${data.kpis.success_rate}%`,
          icon: CheckCircle2,
          hint: "Delivery reliability",
        },
      ]
    : [];

  return (
    <AppShell
      title="Overview"
      subtitle="Instagram DM automation performance"
      actions={
        <Link href="/automations?new=1">
          <Button size="sm">
            <Plus className="h-3.5 w-3.5" />
            New Automation
          </Button>
        </Link>
      }
    >
      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Card key={i} className="h-24 animate-pulse p-4 bg-[var(--bg-subtle)]" />
          ))}
        </div>
      ) : error ? (
        <Card className="p-6 text-sm text-rose-500">{error}</Card>
      ) : data ? (
        <div className="space-y-6">
          {/* KPI Strip */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {kpis.map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.label} className="p-4">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-[var(--text-muted)]">
                      {item.label}
                    </span>
                    <Icon className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                  </div>
                  <div className="mt-2 flex items-baseline justify-between">
                    <span className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
                      {item.value}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-[var(--text-muted)]">{item.hint}</p>
                </Card>
              );
            })}
          </div>

          {/* Chart + Instagram Account Status */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="p-5 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                    DM Activity
                  </h2>
                  <p className="text-xs text-[var(--text-muted)]">
                    Automated DMs sent & leads captured over the last 14 days
                  </p>
                </div>
                <Link
                  href="/analytics"
                  className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent)] hover:underline"
                >
                  Full analytics <ArrowUpRight className="h-3 w-3" />
                </Link>
              </div>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.chart}>
                    <defs>
                      <linearGradient id="dmGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#4f46e5" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: "var(--text-muted)" }}
                      axisLine={false}
                      tickLine={false}
                      width={30}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--bg-surface)",
                        borderColor: "var(--border-strong)",
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="dms_sent"
                      name="DMs Sent"
                      stroke="#4f46e5"
                      strokeWidth={2}
                      fillOpacity={1}
                      fill="url(#dmGrad)"
                    />
                    <Area
                      type="monotone"
                      dataKey="leads_captured"
                      name="Leads"
                      stroke="#10b981"
                      strokeWidth={1.75}
                      fillOpacity={0}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Instagram Status & Quick Actions */}
            <Card className="flex flex-col justify-between p-5">
              <div>
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                    Instagram Account
                  </h2>
                  <Badge variant={data.instagram_status.connected ? "success" : "warning"}>
                    {data.instagram_status.connected ? "Connected" : "Disconnected"}
                  </Badge>
                </div>

                <div className="mt-4 flex items-center gap-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[var(--accent)]">
                    <Instagram className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-[var(--text-primary)]">
                      {data.instagram_status.username
                        ? `@${data.instagram_status.username}`
                        : "No account linked"}
                    </p>
                    <p className="text-xs text-[var(--text-muted)]">
                      {data.instagram_status.is_demo
                        ? "Demo sandbox account"
                        : `${data.instagram_status.followers_count.toLocaleString()} followers`}
                    </p>
                  </div>
                </div>

                <div className="mt-4 space-y-2 text-xs text-[var(--text-secondary)]">
                  <div className="flex items-center justify-between py-1 border-b border-[var(--border-subtle)]">
                    <span>Platform Scope</span>
                    <span className="font-medium text-[var(--text-primary)]">Instagram Only</span>
                  </div>
                  <div className="flex items-center justify-between py-1 border-b border-[var(--border-subtle)]">
                    <span>Integration</span>
                    <span className="font-medium text-[var(--text-primary)]">
                      {data.instagram_status.is_demo ? "Demo Mode" : "Meta Graph API"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between py-1">
                    <span>Total Executions</span>
                    <span className="font-medium text-[var(--text-primary)]">
                      {data.kpis.total_runs}
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-5 flex gap-2">
                <Link href="/settings" className="flex-1">
                  <Button variant="secondary" size="sm" className="w-full">
                    Manage Connection
                  </Button>
                </Link>
                <Link href="/flow-builder" className="flex-1">
                  <Button size="sm" className="w-full">
                    Open Flow Builder
                  </Button>
                </Link>
              </div>
            </Card>
          </div>

          {/* Bottom 3-column operational summary */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            {/* Top Automations */}
            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                  Top Automations
                </h2>
                <Link href="/automations" className="text-xs text-[var(--accent)] hover:underline">
                  View all
                </Link>
              </div>
              <div className="space-y-2.5">
                {data.top_automations.map((a) => (
                  <div
                    key={a.id}
                    className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] px-3 py-2.5"
                  >
                    <div className="min-w-0 pr-2">
                      <p className="truncate text-xs font-medium text-[var(--text-primary)]">
                        {a.name}
                      </p>
                      <p className="text-[11px] text-[var(--text-muted)]">
                        {a.trigger_type.replaceAll("_", " ")} · {a.leads_captured_count} leads
                      </p>
                    </div>
                    <div className="text-right shrink-0">
                      <p className="text-xs font-semibold text-[var(--text-primary)]">
                        {a.dms_sent_count} DMs
                      </p>
                      <Badge variant={a.is_active ? "success" : "neutral"}>
                        {a.is_active ? "Active" : "Paused"}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            {/* Recent Activity */}
            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                  Recent Activity
                </h2>
                <Activity className="h-3.5 w-3.5 text-[var(--text-muted)]" />
              </div>
              <div className="space-y-2.5">
                {data.recent_activity.map((ev) => (
                  <div
                    key={ev.id}
                    className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-2.5 last:border-0 last:pb-0"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-[var(--text-primary)]">
                        @{ev.username}
                      </p>
                      <p className="text-[11px] text-[var(--text-muted)]">
                        Triggered {ev.trigger_source.replaceAll("_", " ")}
                      </p>
                    </div>
                    <Badge variant={ev.status === "completed" ? "success" : "danger"}>
                      {ev.status}
                    </Badge>
                  </div>
                ))}
              </div>
            </Card>

            {/* Recent Conversations */}
            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                  Recent Conversations
                </h2>
                <Link href="/conversations" className="text-xs text-[var(--accent)] hover:underline">
                  Open inbox
                </Link>
              </div>
              <div className="space-y-2.5">
                {data.recent_conversations.map((c) => (
                  <Link
                    key={c.id}
                    href={`/conversations?id=${c.id}`}
                    className="block rounded-lg border border-[var(--border-subtle)] px-3 py-2.5 hover:bg-[var(--bg-subtle)]/50 transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium text-[var(--text-primary)]">
                        @{c.username}
                      </span>
                      <Badge variant={c.is_automated ? "accent" : "neutral"}>
                        {c.is_automated ? "Auto" : "Manual"}
                      </Badge>
                    </div>
                    <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
                      {c.preview || "No messages yet"}
                    </p>
                  </Link>
                ))}
              </div>
            </Card>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
