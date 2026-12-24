"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Download, Plus, Search, Users } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui";
import { apiFetch, getApiBaseUrl, getStoredToken, getStoredWorkspaceId } from "@/lib/api";
import { Contact } from "@/lib/types";

export default function AudiencePage() {
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("all");
  const [tagInput, setTagInput] = useState<Record<string, string>>({});

  const loadContacts = (q = search, source = sourceFilter) => {
    setLoading(true);
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (source !== "all") params.set("source", source);
    apiFetch<Contact[]>(`/audience/contacts?${params.toString()}`)
      .then(setContacts)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadContacts();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceFilter]);

  const handleAddTag = async (contactId: string) => {
    const tagName = (tagInput[contactId] || "").trim();
    if (!tagName) return;
    const updated = await apiFetch<Contact>(`/audience/contacts/${contactId}/tags`, {
      method: "POST",
      body: JSON.stringify({ tag_name: tagName }),
    });
    setContacts((prev) => prev.map((c) => (c.id === contactId ? updated : c)));
    setTagInput((prev) => ({ ...prev, [contactId]: "" }));
  };

  const handleExportCsv = async () => {
    const token = getStoredToken();
    const wsId = getStoredWorkspaceId();
    const res = await fetch(`${getApiBaseUrl()}/audience/export`, {
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(wsId ? { "X-Workspace-Id": wsId } : {}),
      },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "instagram_leads.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell
      title="Audience"
      subtitle="Instagram contacts & captured leads"
      actions={
        <Button variant="secondary" size="sm" onClick={handleExportCsv}>
          <Download className="h-3.5 w-3.5" />
          Export CSV
        </Button>
      }
    >
      <Card className="overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-[var(--border-subtle)] p-4 sm:flex-row sm:items-center sm:justify-between">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadContacts();
            }}
            className="relative w-full sm:max-w-xs"
          >
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
            <Input
              placeholder="Search username, name, email..."
              className="pl-8"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </form>

          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="h-9 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-xs text-[var(--text-primary)]"
          >
            <option value="all">All Lead Sources</option>
            <option value="comment_to_dm">Comment-to-DM</option>
            <option value="keyword_dm">Keyword DM</option>
            <option value="story_reply">Story Reply</option>
          </select>
        </div>

        {loading ? (
          <div className="p-6 text-xs text-[var(--text-muted)]">Loading contacts...</div>
        ) : contacts.length === 0 ? (
          <EmptyState
            icon={<Users className="h-5 w-5" />}
            title="No contacts yet"
            description="Contacts are automatically captured when followers trigger your Instagram automations."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-app)] text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                <tr>
                  <th className="px-4 py-3 font-medium">Instagram User</th>
                  <th className="px-4 py-3 font-medium">Lead Source</th>
                  <th className="px-4 py-3 font-medium">Tags</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Last Interaction</th>
                  <th className="px-4 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {contacts.map((c) => (
                  <tr key={c.id} className="hover:bg-[var(--bg-subtle)]/40">
                    <td className="px-4 py-3">
                      <p className="font-medium text-[var(--text-primary)]">@{c.username}</p>
                      <p className="text-[11px] text-[var(--text-muted)]">
                        {c.full_name || "—"} {c.email ? `· ${c.email}` : ""}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant="neutral">{c.lead_source.replaceAll("_", " ")}</Badge>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap items-center gap-1">
                        {c.tags.map((t) => (
                          <Badge key={t.id} variant="accent">
                            {t.name}
                          </Badge>
                        ))}
                        <div className="inline-flex items-center gap-1">
                          <input
                            placeholder="+ tag"
                            value={tagInput[c.id] || ""}
                            onChange={(e) =>
                              setTagInput((prev) => ({ ...prev, [c.id]: e.target.value }))
                            }
                            onKeyDown={(e) => {
                              if (e.key === "Enter") {
                                e.preventDefault();
                                handleAddTag(c.id);
                              }
                            }}
                            className="w-16 rounded border border-[var(--border-subtle)] bg-transparent px-1.5 py-0.5 text-[11px] focus:outline-none"
                          />
                          <button
                            onClick={() => handleAddTag(c.id)}
                            className="text-[var(--text-muted)] hover:text-[var(--accent)] cursor-pointer"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={c.conversation_status === "resolved" ? "success" : "neutral"}>
                        {c.conversation_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-[var(--text-muted)]">
                      {new Date(c.last_interaction_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {c.conversation_id && (
                        <Link
                          href={`/conversations?id=${c.conversation_id}`}
                          className="text-xs font-medium text-[var(--accent)] hover:underline"
                        >
                          View Chat
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </AppShell>
  );
}
