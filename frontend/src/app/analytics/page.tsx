"use client";

import React, { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/app-shell";
import { Badge, Card } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { AnalyticsOverview } from "@/lib/types";

export default function AnalyticsPage() {
  const [period, setPeriod] = useState<"7d" | "14d" | "30d">("14d");
  const [data, setData] = useState<AnalyticsOverview | null>(null);

  useEffect(() => {
    apiFetch<AnalyticsOverview>(`/analytics/overview?period=${period}`).then(setData);
  }, [period]);

  const conversionRate =
    data && data.kpis.total_dms_sent > 0
      ? ((data.kpis.leads_captured / data.kpis.total_dms_sent) * 100).toFixed(1)
      : "0.0";

  return (
    <AppShell
      title="Analytics"
      subtitle="DM performance, conversion rates & trigger effectiveness"
      actions={
        <div className="flex rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0.5">
          {(["7d", "14d", "30d"] as const).map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer ${
                period === p
                  ? "bg-[var(--accent)] text-white"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      }
    >
      {data && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="p-4">
              <p className="text-xs text-[var(--text-muted)]">Automated Messages</p>
              <p className="mt-1.5 text-2xl font-semibold text-[var(--text-primary)]">
                {data.kpis.total_dms_sent}
              </p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-[var(--text-muted)]">Conversations Initiated</p>
              <p className="mt-1.5 text-2xl font-semibold text-[var(--text-primary)]">
                {data.kpis.conversations_initiated}
              </p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-[var(--text-muted)]">Leads Captured</p>
              <p className="mt-1.5 text-2xl font-semibold text-[var(--text-primary)]">
                {data.kpis.leads_captured}
              </p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-[var(--text-muted)]">Lead Conversion Rate</p>
              <p className="mt-1.5 text-2xl font-semibold text-[var(--text-primary)]">
                {conversionRate}%
              </p>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="p-5 lg:col-span-2">
              <h2 className="mb-4 text-sm font-semibold text-[var(--text-primary)]">
                Daily Messages & Leads ({period})
              </h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.chart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                    <YAxis tick={{ fontSize: 11, fill: "var(--text-muted)" }} width={30} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="dms_sent"
                      name="DMs Sent"
                      stroke="#4f46e5"
                      fill="#4f46e5"
                      fillOpacity={0.14}
                    />
                    <Area
                      type="monotone"
                      dataKey="leads_captured"
                      name="Leads"
                      stroke="#10b981"
                      fill="#10b981"
                      fillOpacity={0.12}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="mb-4 text-sm font-semibold text-[var(--text-primary)]">
                Most Effective Triggers
              </h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.trigger_breakdown}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
                    <XAxis dataKey="trigger" tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
                    <YAxis tick={{ fontSize: 11, fill: "var(--text-muted)" }} width={30} />
                    <Tooltip />
                    <Bar dataKey="runs" name="Runs" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold text-[var(--text-primary)]">
              Automation Performance Breakdown
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] text-[11px] uppercase text-[var(--text-muted)]">
                  <tr>
                    <th className="py-2.5 font-medium">Automation</th>
                    <th className="py-2.5 font-medium">Trigger</th>
                    <th className="py-2.5 font-medium">Runs</th>
                    <th className="py-2.5 font-medium">DMs Sent</th>
                    <th className="py-2.5 font-medium">Leads</th>
                    <th className="py-2.5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {data.top_automations.map((a) => (
                    <tr key={a.id}>
                      <td className="py-2.5 font-medium text-[var(--text-primary)]">{a.name}</td>
                      <td className="py-2.5 text-[var(--text-muted)]">
                        {a.trigger_type.replaceAll("_", " ")}
                      </td>
                      <td className="py-2.5">{a.runs_count}</td>
                      <td className="py-2.5">{a.dms_sent_count}</td>
                      <td className="py-2.5">{a.leads_captured_count}</td>
                      <td className="py-2.5">
                        <Badge variant={a.is_active ? "success" : "neutral"}>
                          {a.is_active ? "Active" : "Paused"}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
