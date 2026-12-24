"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  GitBranch,
  Play,
  Plus,
  Power,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, Input, Textarea } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { Automation } from "@/lib/types";

const TRIGGER_LABELS: Record<string, string> = {
  comment_to_dm: "Comment-to-DM",
  story_reply: "Story Reply",
  keyword_dm: "Keyword DM",
  welcome_message: "Welcome Message",
  link_delivery: "Link Delivery",
};

export default function AutomationsPage() {
  const [automations, setAutomations] = useState<Automation[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [showSimulate, setShowSimulate] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Quick 2-minute Create Form
  const [name, setName] = useState("");
  const [triggerType, setTriggerType] = useState<Automation["trigger_type"]>("comment_to_dm");
  const [matchType, setMatchType] = useState<Automation["match_type"]>("contains");
  const [keywordsRaw, setKeywordsRaw] = useState("GUIDE");
  const [dmMessage, setDmMessage] = useState("Hey! Here is the link you requested:");
  const [dmLinkUrl, setDmLinkUrl] = useState("");
  const [dmLinkLabel, setDmLinkLabel] = useState("Open Resource");
  const [commentReply, setCommentReply] = useState("Sent it to your DMs!");
  const [commentReplyEnabled, setCommentReplyEnabled] = useState(true);
  const [activateImmediately, setActivateImmediately] = useState(true);
  const [saving, setSaving] = useState(false);

  // Simulator State
  const [simTrigger, setSimTrigger] = useState("comment_to_dm");
  const [simUser, setSimUser] = useState("alex.creator");
  const [simText, setSimText] = useState("GUIDE");
  const [simResult, setSimResult] = useState<string | null>(null);
  const [simulating, setSimulating] = useState(false);

  const loadAutomations = () => {
    setLoading(true);
    apiFetch<Automation[]>("/automations")
      .then(setAutomations)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load automations"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAutomations();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const keywords = keywordsRaw
        .split(",")
        .map((k) => k.trim())
        .filter(Boolean);
      await apiFetch("/automations", {
        method: "POST",
        body: JSON.stringify({
          name,
          trigger_type: triggerType,
          match_type: matchType,
          keywords,
          comment_reply_enabled: triggerType === "comment_to_dm" && commentReplyEnabled,
          comment_reply_text: commentReply,
          dm_message: dmMessage,
          dm_link_url: dmLinkUrl || null,
          dm_link_label: dmLinkLabel || null,
          is_active: activateImmediately,
        }),
      });
      setShowCreate(false);
      setName("");
      loadAutomations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create automation");
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async (id: string) => {
    try {
      const updated = await apiFetch<Automation>(`/automations/${id}/toggle`, {
        method: "POST",
      });
      setAutomations((prev) => prev.map((a) => (a.id === id ? updated : a)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to toggle automation");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiFetch(`/automations/${id}`, { method: "DELETE" });
      setAutomations((prev) => prev.filter((a) => a.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete automation");
    }
  };

  const handleSimulate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSimulating(true);
    setSimResult(null);
    try {
      const res = await apiFetch<{ matched_count: number; executions: unknown[] }>(
        "/automations/simulate",
        {
          method: "POST",
          body: JSON.stringify({
            trigger_type: simTrigger,
            sender_username: simUser,
            text: simText,
          }),
        }
      );
      setSimResult(
        res.matched_count > 0
          ? `Matched ${res.matched_count} automation(s)! DM sent to @${simUser} and logged in Conversations.`
          : "No active automation matched that keyword/trigger."
      );
      loadAutomations();
    } catch (err) {
      setSimResult(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setSimulating(false);
    }
  };

  return (
    <AppShell
      title="Automations"
      subtitle="Comment-to-DM, Story Replies, Keyword & Link triggers"
      actions={
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => setShowSimulate(true)}>
            <Play className="h-3.5 w-3.5" />
            Simulate Trigger
          </Button>
          <Button size="sm" onClick={() => setShowCreate(true)}>
            <Plus className="h-3.5 w-3.5" />
            Create Automation
          </Button>
        </div>
      }
    >
      {error && (
        <div className="mb-4 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-600 dark:text-rose-400">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Card key={i} className="h-24 animate-pulse bg-[var(--bg-subtle)]" />
          ))}
        </div>
      ) : automations.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Zap className="h-5 w-5" />}
            title="No Instagram automations yet"
            description="Launch your first Comment-to-DM or Keyword automation in under 2 minutes."
            action={
              <Button size="sm" onClick={() => setShowCreate(true)}>
                <Plus className="h-3.5 w-3.5" />
                Create your first automation
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="space-y-3">
          {automations.map((auto) => (
            <Card key={auto.id} className="p-4">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                      {auto.name}
                    </h3>
                    <Badge variant="accent">
                      {TRIGGER_LABELS[auto.trigger_type] || auto.trigger_type}
                    </Badge>
                    <Badge variant={auto.is_active ? "success" : "neutral"}>
                      {auto.is_active ? "Active" : auto.is_draft ? "Draft" : "Paused"}
                    </Badge>
                  </div>
                  <p className="text-xs text-[var(--text-muted)] truncate max-w-2xl">
                    {auto.dm_message || "Configured via visual workflow"}
                  </p>
                  {auto.keywords.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                      <span className="text-[11px] text-[var(--text-muted)]">Keywords:</span>
                      {auto.keywords.map((kw) => (
                        <span
                          key={kw}
                          className="rounded border border-[var(--border-subtle)] bg-[var(--bg-app)] px-1.5 py-0.5 font-mono text-[11px] text-[var(--text-secondary)]"
                        >
                          {kw}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-4 shrink-0">
                  <div className="hidden md:flex items-center gap-5 text-right pr-2">
                    <div>
                      <p className="text-xs font-semibold text-[var(--text-primary)]">
                        {auto.runs_count}
                      </p>
                      <p className="text-[11px] text-[var(--text-muted)]">Runs</p>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-[var(--text-primary)]">
                        {auto.dms_sent_count}
                      </p>
                      <p className="text-[11px] text-[var(--text-muted)]">DMs</p>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-[var(--text-primary)]">
                        {auto.leads_captured_count}
                      </p>
                      <p className="text-[11px] text-[var(--text-muted)]">Leads</p>
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <Link href={`/flow-builder?id=${auto.id}`}>
                      <Button variant="secondary" size="sm">
                        <GitBranch className="h-3.5 w-3.5" />
                        Flow
                      </Button>
                    </Link>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => handleToggle(auto.id)}
                      title={auto.is_active ? "Pause automation" : "Activate automation"}
                    >
                      <Power
                        className={`h-3.5 w-3.5 ${
                          auto.is_active ? "text-emerald-500" : "text-[var(--text-muted)]"
                        }`}
                      />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleDelete(auto.id)}
                      title="Delete automation"
                    >
                      <Trash2 className="h-3.5 w-3.5 text-rose-500" />
                    </Button>
                  </div>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* 2-Minute Quick Automation Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <Card className="w-full max-w-lg p-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Create Instagram Automation
                </h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Configure trigger, keywords, and automated DM in under 2 minutes
                </p>
              </div>
              <button
                onClick={() => setShowCreate(false)}
                className="text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Automation Name
                </label>
                <Input
                  placeholder="e.g. Comment GUIDE -> Notion Template"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Trigger Type
                  </label>
                  <select
                    value={triggerType}
                    onChange={(e) =>
                      setTriggerType(e.target.value as Automation["trigger_type"])
                    }
                    className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-sm text-[var(--text-primary)]"
                  >
                    <option value="comment_to_dm">Comment-to-DM</option>
                    <option value="story_reply">Story Reply</option>
                    <option value="keyword_dm">Keyword DM</option>
                    <option value="welcome_message">Welcome Message</option>
                    <option value="link_delivery">Link Delivery</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Keyword Match
                  </label>
                  <select
                    value={matchType}
                    onChange={(e) => setMatchType(e.target.value as Automation["match_type"])}
                    className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-sm text-[var(--text-primary)]"
                  >
                    <option value="contains">Contains keyword</option>
                    <option value="exact">Exact match</option>
                    <option value="starts_with">Starts with</option>
                    <option value="any">Any message/reply</option>
                  </select>
                </div>
              </div>

              {matchType !== "any" && (
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Trigger Keywords (comma-separated)
                  </label>
                  <Input
                    placeholder="GUIDE, LINK, FREE"
                    value={keywordsRaw}
                    onChange={(e) => setKeywordsRaw(e.target.value)}
                  />
                </div>
              )}

              {triggerType === "comment_to_dm" && (
                <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 space-y-2">
                  <label className="flex items-center gap-2 text-xs font-medium text-[var(--text-primary)] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={commentReplyEnabled}
                      onChange={(e) => setCommentReplyEnabled(e.target.checked)}
                      className="accent-[var(--accent)]"
                    />
                    Also reply publicly to the comment
                  </label>
                  {commentReplyEnabled && (
                    <Input
                      value={commentReply}
                      onChange={(e) => setCommentReply(e.target.value)}
                      placeholder="Sent it to your DMs!"
                    />
                  )}
                </div>
              )}

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Automated DM Message
                </label>
                <Textarea
                  rows={3}
                  value={dmMessage}
                  onChange={(e) => setDmMessage(e.target.value)}
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Link URL (optional)
                  </label>
                  <Input
                    type="url"
                    placeholder="https://..."
                    value={dmLinkUrl}
                    onChange={(e) => setDmLinkUrl(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Button / Link Label
                  </label>
                  <Input
                    placeholder="Download Guide"
                    value={dmLinkLabel}
                    onChange={(e) => setDmLinkLabel(e.target.value)}
                  />
                </div>
              </div>

              <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={activateImmediately}
                  onChange={(e) => setActivateImmediately(e.target.checked)}
                  className="accent-[var(--accent)]"
                />
                Activate immediately after creating
              </label>

              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="secondary" onClick={() => setShowCreate(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={saving}>
                  {saving ? "Creating..." : "Create Automation"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* Live Trigger Simulator Modal */}
      {showSimulate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Simulate Instagram Trigger
                </h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Test your active automations without waiting for live webhooks
                </p>
              </div>
              <button
                onClick={() => setShowSimulate(false)}
                className="text-[var(--text-muted)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSimulate} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Event Type
                </label>
                <select
                  value={simTrigger}
                  onChange={(e) => setSimTrigger(e.target.value)}
                  className="h-9 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-sm text-[var(--text-primary)]"
                >
                  <option value="comment_to_dm">Instagram Comment</option>
                  <option value="keyword_dm">Direct Message</option>
                  <option value="story_reply">Story Reply</option>
                </select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Follower Username
                </label>
                <Input value={simUser} onChange={(e) => setSimUser(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Comment / Message Text
                </label>
                <Input value={simText} onChange={(e) => setSimText(e.target.value)} required />
              </div>

              {simResult && (
                <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-xs text-[var(--text-primary)]">
                  {simResult}
                </div>
              )}

              <div className="flex justify-end gap-2">
                <Button type="button" variant="secondary" onClick={() => setShowSimulate(false)}>
                  Close
                </Button>
                <Button type="submit" disabled={simulating}>
                  <Play className="h-3.5 w-3.5" />
                  {simulating ? "Running..." : "Run Simulation"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
