"use client";

import React, { useEffect, useState } from "react";
import { Bot, Check, ExternalLink, MessageSquare, Search, Send, User } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { Conversation } from "@/lib/types";

export default function ConversationsPage() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [selected, setSelected] = useState<Conversation | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [replyText, setReplyText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadList = (q = search, status = statusFilter) => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (status !== "all") params.set("status", status);
    apiFetch<Conversation[]>(`/inbox/conversations?${params.toString()}`).then((list) => {
      setConversations(list);
      if (!selected && list.length > 0) {
        loadDetail(list[0].id);
      }
    });
  };

  const loadDetail = (id: string) => {
    apiFetch<Conversation>(`/inbox/conversations/${id}`).then(setSelected);
  };

  useEffect(() => {
    loadList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadList();
  };

  const handleSendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !replyText.trim()) return;
    setSending(true);
    setError(null);
    try {
      await apiFetch(`/inbox/conversations/${selected.id}/reply`, {
        method: "POST",
        body: JSON.stringify({ content: replyText }),
      });
      setReplyText("");
      loadDetail(selected.id);
      loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send reply");
    } finally {
      setSending(false);
    }
  };

  const handleToggleResolve = async () => {
    if (!selected) return;
    const nextStatus = selected.status === "resolved" ? "open" : "resolved";
    const updated = await apiFetch<Conversation>(`/inbox/conversations/${selected.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });
    setSelected({ ...selected, status: updated.status });
    loadList();
  };

  return (
    <AppShell title="Conversations" subtitle="Instagram DM inbox">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 h-[calc(100vh-10rem)] min-h-[540px]">
        {/* Left: Conversation List */}
        <Card className="lg:col-span-4 flex flex-col overflow-hidden">
          <div className="border-b border-[var(--border-subtle)] p-3 space-y-2.5">
            <form onSubmit={handleSearch} className="relative">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <Input
                placeholder="Search @username or message..."
                className="pl-8"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </form>
            <div className="flex gap-1.5">
              {["all", "open", "resolved"].map((st) => (
                <button
                  key={st}
                  onClick={() => setStatusFilter(st)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize cursor-pointer ${
                    statusFilter === st
                      ? "bg-[var(--accent-soft)] text-[var(--accent)]"
                      : "text-[var(--text-muted)] hover:bg-[var(--bg-subtle)]"
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-[var(--border-subtle)]">
            {conversations.length === 0 ? (
              <EmptyState
                icon={<MessageSquare className="h-5 w-5" />}
                title="No conversations"
                description="Simulated or incoming Instagram DMs will appear here."
              />
            ) : (
              conversations.map((c) => (
                <button
                  key={c.id}
                  onClick={() => loadDetail(c.id)}
                  className={`w-full text-left p-3.5 hover:bg-[var(--bg-subtle)]/60 transition-colors cursor-pointer ${
                    selected?.id === c.id ? "bg-[var(--bg-subtle)]" : ""
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[var(--text-primary)]">
                      @{c.contact?.username || "unknown"}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <Badge variant={c.is_automated ? "accent" : "neutral"}>
                        {c.is_automated ? "Auto" : "Manual"}
                      </Badge>
                    </div>
                  </div>
                  <p className="mt-1 truncate text-xs text-[var(--text-muted)]">
                    {c.last_message_preview || "No messages"}
                  </p>
                </button>
              ))
            )}
          </div>
        </Card>

        {/* Center: Message Thread */}
        <Card className="lg:col-span-5 flex flex-col overflow-hidden">
          {selected ? (
            <>
              <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-4 py-3">
                <div>
                  <p className="text-sm font-semibold text-[var(--text-primary)]">
                    @{selected.contact?.username}
                  </p>
                  <p className="text-[11px] text-[var(--text-muted)]">
                    {selected.contact?.full_name || "Instagram Follower"} ·{" "}
                    {selected.contact?.lead_source.replaceAll("_", " ")}
                  </p>
                </div>
                <Button variant="secondary" size="sm" onClick={handleToggleResolve}>
                  <Check className="h-3.5 w-3.5" />
                  {selected.status === "resolved" ? "Reopen" : "Resolve"}
                </Button>
              </div>

              <div className="flex-1 overflow-y-auto p-4 space-y-3">
                {(selected.messages || []).map((m) => {
                  const isOutbound = m.direction === "outbound";
                  return (
                    <div
                      key={m.id}
                      className={`flex flex-col ${isOutbound ? "items-end" : "items-start"}`}
                    >
                      <div
                        className={`max-w-[82%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed ${
                          isOutbound
                            ? "bg-[var(--accent)] text-white"
                            : "bg-[var(--bg-subtle)] text-[var(--text-primary)]"
                        }`}
                      >
                        <p>{m.content}</p>
                        {m.link_url && (
                          <a
                            href={m.link_url}
                            target="_blank"
                            rel="noreferrer"
                            className="mt-1.5 inline-flex items-center gap-1 underline opacity-90"
                          >
                            {m.link_url}
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                      <span className="mt-1 flex items-center gap-1 text-[10px] text-[var(--text-muted)]">
                        {m.sender_type === "automation" ? (
                          <Bot className="h-2.5 w-2.5" />
                        ) : (
                          <User className="h-2.5 w-2.5" />
                        )}
                        {m.sender_type} · {m.delivery_status}
                      </span>
                    </div>
                  );
                })}
              </div>

              <form
                onSubmit={handleSendReply}
                className="border-t border-[var(--border-subtle)] p-3 space-y-2"
              >
                {error && <p className="text-[11px] text-rose-500">{error}</p>}
                <div className="flex gap-2">
                  <Input
                    placeholder="Write a manual Instagram DM reply..."
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                  />
                  <Button type="submit" size="sm" disabled={sending || !replyText.trim()}>
                    <Send className="h-3.5 w-3.5" />
                    Send
                  </Button>
                </div>
              </form>
            </>
          ) : (
            <EmptyState
              icon={<MessageSquare className="h-5 w-5" />}
              title="Select a conversation"
              description="Choose a thread from the left to view message history and reply."
            />
          )}
        </Card>

        {/* Right: Contact Details */}
        <Card className="lg:col-span-3 p-4 overflow-y-auto">
          {selected?.contact ? (
            <div className="space-y-4">
              <div>
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  Contact Details
                </h3>
                <p className="text-xs text-[var(--text-muted)]">@{selected.contact.username}</p>
              </div>

              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1.5 border-b border-[var(--border-subtle)]">
                  <span className="text-[var(--text-muted)]">Name</span>
                  <span className="font-medium text-[var(--text-primary)]">
                    {selected.contact.full_name || "—"}
                  </span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-[var(--border-subtle)]">
                  <span className="text-[var(--text-muted)]">Email</span>
                  <span className="font-medium text-[var(--text-primary)]">
                    {selected.contact.email || "Not captured"}
                  </span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-[var(--border-subtle)]">
                  <span className="text-[var(--text-muted)]">Source</span>
                  <span className="font-medium text-[var(--text-primary)]">
                    {selected.contact.lead_source.replaceAll("_", " ")}
                  </span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-[var(--text-muted)]">Status</span>
                  <Badge variant={selected.status === "resolved" ? "success" : "accent"}>
                    {selected.status}
                  </Badge>
                </div>
              </div>

              <div>
                <p className="mb-2 text-xs font-medium text-[var(--text-secondary)]">Lead Tags</p>
                <div className="flex flex-wrap gap-1.5">
                  {selected.contact.tags.length > 0 ? (
                    selected.contact.tags.map((t) => (
                      <Badge key={t.id} variant="neutral">
                        {t.name}
                      </Badge>
                    ))
                  ) : (
                    <span className="text-xs text-[var(--text-muted)]">No tags applied</span>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="text-xs text-[var(--text-muted)]">No contact selected.</div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
