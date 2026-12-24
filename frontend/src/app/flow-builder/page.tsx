"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  addEdge,
  Background,
  Connection,
  Controls,
  Edge,
  MiniMap,
  Node,
  ReactFlow,
  useEdgesState,
  useNodesState,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  GitBranch,
  Link2,
  MessageSquare,
  Play,
  Plus,
  Save,
  Sparkles,
  Tag,
  Trash2,
  Zap,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, Input, Textarea } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { Automation } from "@/lib/types";

const NODE_PALETTE = [
  { type: "trigger", label: "Trigger", icon: Zap, color: "#4f46e5" },
  { type: "condition", label: "Condition", icon: GitBranch, color: "#d97706" },
  { type: "send_message", label: "Send Message", icon: MessageSquare, color: "#059669" },
  { type: "send_link", label: "Send Link", icon: Link2, color: "#0284c7" },
  { type: "delay", label: "Delay", icon: Clock, color: "#7c3aed" },
  { type: "collect_info", label: "Collect Info", icon: Sparkles, color: "#db2777" },
  { type: "action", label: "Action (Tag)", icon: Tag, color: "#0d9488" },
  { type: "end", label: "End", icon: CheckCircle2, color: "#71717a" },
] as const;

interface ApiWorkflowNode {
  node_key: string;
  node_type: string;
  label: string;
  position_x: number;
  position_y: number;
  config: Record<string, unknown>;
}

interface ApiWorkflowEdge {
  edge_key: string;
  source_node_key: string;
  target_node_key: string;
  source_handle?: string | null;
  label?: string | null;
}

function FlowBuilderContent() {
  const searchParams = useSearchParams();
  const initialId = searchParams.get("id");

  const [automations, setAutomations] = useState<Automation[]>([]);
  const [selectedId, setSelectedId] = useState<string>(initialId || "");
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<{
    type: "ok" | "error";
    text: string;
    warnings?: string[];
  } | null>(null);

  useEffect(() => {
    apiFetch<Automation[]>("/automations").then((list) => {
      setAutomations(list);
      if (!selectedId && list.length > 0) {
        setSelectedId(list[0].id);
      }
    });
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId) return;
    apiFetch<{
      nodes: ApiWorkflowNode[];
      connections: ApiWorkflowEdge[];
    }>(`/workflows/${selectedId}`)
      .then((res) => {
        const mappedNodes: Node[] = res.nodes.map((n) => ({
          id: n.node_key,
          position: { x: n.position_x, y: n.position_y },
          data: {
            label: n.label,
            nodeType: n.node_type,
            config: n.config || {},
          },
          style: {
            background: "var(--bg-surface)",
            color: "var(--text-primary)",
            border: "1px solid var(--border-strong)",
            borderRadius: "10px",
            padding: "10px 14px",
            fontSize: "12px",
            fontWeight: 500,
            minWidth: 170,
          },
        }));
        const mappedEdges: Edge[] = res.connections.map((e) => ({
          id: e.edge_key,
          source: e.source_node_key,
          target: e.target_node_key,
          sourceHandle: e.source_handle || undefined,
          label: e.label || undefined,
          animated: true,
        }));
        setNodes(mappedNodes);
        setEdges(mappedEdges);
        setSelectedNode(null);
      })
      .catch(() => {});
  }, [selectedId, setNodes, setEdges]);

  const onConnect = useCallback(
    (params: Connection) =>
      setEdges((eds) => addEdge({ ...params, animated: true }, eds)),
    [setEdges]
  );

  const addNode = (type: string, label: string) => {
    const id = `node_${type}_${Date.now().toString().slice(-4)}`;
    const newNode: Node = {
      id,
      position: { x: 240 + Math.random() * 180, y: 120 + Math.random() * 160 },
      data: {
        label,
        nodeType: type,
        config:
          type === "send_message"
            ? { message: "Thanks for reaching out!" }
            : type === "send_link"
              ? { message: "Here is your link:", url: "https://example.com", button_label: "Open" }
              : type === "delay"
                ? { seconds: 5 }
                : {},
      },
      style: {
        background: "var(--bg-surface)",
        color: "var(--text-primary)",
        border: "1px solid var(--border-strong)",
        borderRadius: "10px",
        padding: "10px 14px",
        fontSize: "12px",
        fontWeight: 500,
        minWidth: 170,
      },
    };
    setNodes((nds) => [...nds, newNode]);
    setSelectedNode(newNode);
  };

  const updateSelectedNode = (patch: { label?: string; config?: Record<string, unknown> }) => {
    if (!selectedNode) return;
    setNodes((nds) =>
      nds.map((n) => {
        if (n.id !== selectedNode.id) return n;
        const updated: Node = {
          ...n,
          data: {
            ...n.data,
            label: patch.label ?? n.data.label,
            config: patch.config ?? n.data.config,
          },
        };
        setSelectedNode(updated);
        return updated;
      })
    );
  };

  const deleteSelectedNode = () => {
    if (!selectedNode) return;
    setNodes((nds) => nds.filter((n) => n.id !== selectedNode.id));
    setEdges((eds) =>
      eds.filter((e) => e.source !== selectedNode.id && e.target !== selectedNode.id)
    );
    setSelectedNode(null);
  };

  const handleSave = async () => {
    if (!selectedId) return;
    setSaving(true);
    setStatusMsg(null);
    try {
      const res = await apiFetch<{
        saved: boolean;
        validation: { valid: boolean; errors: string[]; warnings: string[] };
      }>(`/workflows/${selectedId}`, {
        method: "PUT",
        body: JSON.stringify({
          nodes: nodes.map((n) => ({
            node_key: n.id,
            node_type: (n.data.nodeType as string) || "send_message",
            label: (n.data.label as string) || "Node",
            position_x: n.position.x,
            position_y: n.position.y,
            config: (n.data.config as Record<string, unknown>) || {},
          })),
          connections: edges.map((e, idx) => ({
            edge_key: e.id || `edge_${idx}`,
            source_node_key: e.source,
            target_node_key: e.target,
            source_handle: e.sourceHandle || null,
            label: typeof e.label === "string" ? e.label : null,
          })),
        }),
      });
      if (!res.validation.valid) {
        setStatusMsg({
          type: "error",
          text: res.validation.errors.join(" "),
          warnings: res.validation.warnings,
        });
      } else {
        setStatusMsg({
          type: "ok",
          text: "Workflow saved & validated.",
          warnings: res.validation.warnings,
        });
      }
    } catch (err) {
      setStatusMsg({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to save workflow",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async () => {
    if (!selectedId) return;
    const updated = await apiFetch<Automation>(`/automations/${selectedId}/toggle`, {
      method: "POST",
    });
    setAutomations((prev) => prev.map((a) => (a.id === selectedId ? updated : a)));
  };

  const currentAuto = automations.find((a) => a.id === selectedId);
  const nodeConfig = (selectedNode?.data?.config as Record<string, unknown>) || {};
  const nodeType = (selectedNode?.data?.nodeType as string) || "";

  return (
    <AppShell
      title="Flow Builder"
      subtitle="Visual Instagram DM workflow editor"
      actions={
        <div className="flex items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="h-8 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 text-xs text-[var(--text-primary)]"
          >
            {automations.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          {currentAuto && (
            <Button variant="secondary" size="sm" onClick={handleToggleActive}>
              <Play className="h-3 w-3" />
              {currentAuto.is_active ? "Pause" : "Activate"}
            </Button>
          )}
          <Button size="sm" onClick={handleSave} disabled={saving}>
            <Save className="h-3.5 w-3.5" />
            {saving ? "Saving..." : "Save Flow"}
          </Button>
        </div>
      }
    >
      {statusMsg && (
        <div
          className={`mb-3 flex items-center gap-2 rounded-lg border px-3 py-2 text-xs ${
            statusMsg.type === "ok"
              ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
              : "border-rose-500/20 bg-rose-500/10 text-rose-600 dark:text-rose-400"
          }`}
        >
          {statusMsg.type === "ok" ? (
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
          ) : (
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          )}
          <span>{statusMsg.text}</span>
          {statusMsg.warnings && statusMsg.warnings.length > 0 && (
            <span className="text-amber-500">({statusMsg.warnings.join(" ")})</span>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 h-[calc(100vh-11rem)] min-h-[540px]">
        {/* Left Node Palette */}
        <Card className="lg:col-span-2 p-3 overflow-y-auto">
          <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
            Add Nodes
          </p>
          <div className="space-y-1.5">
            {NODE_PALETTE.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.type}
                  onClick={() => addNode(item.type, item.label)}
                  className="flex w-full items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-2 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-subtle)] transition-colors cursor-pointer"
                >
                  <span className="flex items-center gap-2">
                    <Icon className="h-3.5 w-3.5" style={{ color: item.color }} />
                    {item.label}
                  </span>
                  <Plus className="h-3 w-3 text-[var(--text-muted)]" />
                </button>
              );
            })}
          </div>
        </Card>

        {/* Center React Flow Canvas */}
        <Card className="lg:col-span-7 overflow-hidden relative">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => setSelectedNode(node)}
            fitView
          >
            <Background gap={16} size={1} />
            <Controls />
            <MiniMap zoomable pannable />
          </ReactFlow>
        </Card>

        {/* Right Node Inspector */}
        <Card className="lg:col-span-3 p-4 overflow-y-auto">
          {selectedNode ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <Badge variant="accent">{nodeType.replaceAll("_", " ")}</Badge>
                <button
                  onClick={deleteSelectedNode}
                  className="text-rose-500 hover:text-rose-600 cursor-pointer"
                  title="Delete node"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--text-secondary)]">
                  Node Label
                </label>
                <Input
                  value={(selectedNode.data.label as string) || ""}
                  onChange={(e) => updateSelectedNode({ label: e.target.value })}
                />
              </div>

              {(nodeType === "send_message" || nodeType === "send_link") && (
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    DM Message
                  </label>
                  <Textarea
                    rows={3}
                    value={(nodeConfig.message as string) || ""}
                    onChange={(e) =>
                      updateSelectedNode({
                        config: { ...nodeConfig, message: e.target.value },
                      })
                    }
                  />
                </div>
              )}

              {nodeType === "send_link" && (
                <>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Destination URL
                    </label>
                    <Input
                      value={(nodeConfig.url as string) || ""}
                      onChange={(e) =>
                        updateSelectedNode({
                          config: { ...nodeConfig, url: e.target.value },
                        })
                      }
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--text-secondary)]">
                      Button Label
                    </label>
                    <Input
                      value={(nodeConfig.button_label as string) || ""}
                      onChange={(e) =>
                        updateSelectedNode({
                          config: { ...nodeConfig, button_label: e.target.value },
                        })
                      }
                    />
                  </div>
                </>
              )}

              {nodeType === "condition" && (
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Match Keyword Value
                  </label>
                  <Input
                    value={(nodeConfig.value as string) || ""}
                    onChange={(e) =>
                      updateSelectedNode({
                        config: { ...nodeConfig, operator: "contains", value: e.target.value },
                      })
                    }
                  />
                </div>
              )}

              {nodeType === "delay" && (
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Delay (seconds)
                  </label>
                  <Input
                    type="number"
                    min={1}
                    value={(nodeConfig.seconds as number) || 5}
                    onChange={(e) =>
                      updateSelectedNode({
                        config: { ...nodeConfig, seconds: Number(e.target.value) },
                      })
                    }
                  />
                </div>
              )}

              {nodeType === "action" && (
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Apply Tag Name
                  </label>
                  <Input
                    value={(nodeConfig.tag_name as string) || ""}
                    onChange={(e) =>
                      updateSelectedNode({
                        config: {
                          ...nodeConfig,
                          action_type: "add_tag",
                          tag_name: e.target.value,
                        },
                      })
                    }
                  />
                </div>
              )}

              {nodeType === "collect_info" && (
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--text-secondary)]">
                    Prompt Message
                  </label>
                  <Textarea
                    rows={2}
                    value={(nodeConfig.prompt as string) || "Could you share your email?"}
                    onChange={(e) =>
                      updateSelectedNode({
                        config: { ...nodeConfig, field: "email", prompt: e.target.value },
                      })
                    }
                  />
                </div>
              )}
            </div>
          ) : (
            <div className="flex h-full flex-col items-center justify-center text-center px-3">
              <GitBranch className="h-6 w-6 text-[var(--text-muted)] mb-2" />
              <p className="text-xs font-medium text-[var(--text-primary)]">
                Select a node to configure
              </p>
              <p className="mt-1 text-[11px] text-[var(--text-muted)]">
                Drag nodes on the canvas, connect handles, and click Save Flow.
              </p>
            </div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}

export default function FlowBuilderPage() {
  return (
    <Suspense fallback={<div className="p-6 text-xs text-[var(--text-muted)]">Loading builder...</div>}>
      <FlowBuilderContent />
    </Suspense>
  );
}
