"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Bell,
  GitBranch,
  Instagram,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  Settings,
  Sun,
  Users,
  X,
  Zap,
} from "lucide-react";
import { apiFetch, clearAuthSession, getStoredToken } from "@/lib/api";
import { InstagramAccount, User, Workspace } from "@/lib/types";
import { useTheme } from "@/components/theme-provider";
import { Badge, cn } from "@/components/ui";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/automations", label: "Automations", icon: Zap },
  { href: "/flow-builder", label: "Flow Builder", icon: GitBranch },
  { href: "/conversations", label: "Conversations", icon: MessageSquare },
  { href: "/audience", label: "Audience", icon: Users },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [igAccount, setIgAccount] = useState<InstagramAccount | null>(null);
  const [showNotifs, setShowNotifs] = useState(false);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    Promise.all([
      apiFetch<{ user: User; workspaces: Workspace[] }>("/auth/me"),
      apiFetch<{ accounts: InstagramAccount[]; demo_mode: boolean }>("/instagram/status"),
    ])
      .then(([me, ig]) => {
        setUser(me.user);
        setWorkspace(me.workspaces[0] || null);
        setIgAccount(ig.accounts[0] || null);
      })
      .catch(() => {
        // handled by apiFetch 401 redirect
      });
  }, [router]);

  const handleLogout = () => {
    clearAuthSession();
    router.push("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[var(--bg-surface)] border-r border-[var(--border-subtle)] px-3 py-4">
      <div>
        <div className="flex items-center justify-between px-2.5 pb-5">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--accent)] text-white">
              <Instagram className="h-4 w-4" />
            </div>
            <span className="text-sm font-semibold tracking-tight text-[var(--text-primary)]">
              AutoDM
            </span>
          </Link>
          <button
            className="lg:hidden text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            onClick={() => setMobileOpen(false)}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors",
                  active
                    ? "bg-[var(--bg-subtle)] text-[var(--text-primary)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]/60 hover:text-[var(--text-primary)]"
                )}
              >
                <Icon
                  className={cn(
                    "h-4 w-4 shrink-0",
                    active ? "text-[var(--accent)]" : "text-[var(--text-muted)]"
                  )}
                />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Bottom sidebar: Connected Instagram Account, Workspace, User Profile */}
      <div className="space-y-2 border-t border-[var(--border-subtle)] pt-3">
        <Link
          href="/settings"
          className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-2 hover:bg-[var(--bg-subtle)] transition-colors"
        >
          <div className="flex items-center gap-2 min-w-0">
            <span
              className={cn(
                "h-2 w-2 rounded-full shrink-0",
                igAccount ? "bg-emerald-500" : "bg-amber-500"
              )}
            />
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-[var(--text-primary)]">
                {igAccount ? `@${igAccount.username}` : "Connect Instagram"}
              </p>
              <p className="text-[11px] text-[var(--text-muted)]">
                {igAccount ? (igAccount.is_demo ? "Demo Account" : "Live Graph API") : "Not connected"}
              </p>
            </div>
          </div>
          <Instagram className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
        </Link>

        <div className="flex items-center justify-between px-2 py-1.5">
          <div className="min-w-0">
            <p className="truncate text-xs font-medium text-[var(--text-primary)]">
              {user?.full_name || "Loading..."}
            </p>
            <p className="truncate text-[11px] text-[var(--text-muted)]">
              {workspace?.name || "Workspace"}
            </p>
          </div>
          <button
            onClick={handleLogout}
            title="Sign out"
            className="rounded-md p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg-app)]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-black/40" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Navigation */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/85 backdrop-blur-md px-4 lg:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="lg:hidden rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)]"
              onClick={() => setMobileOpen(true)}
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <span className="hidden sm:inline text-xs text-[var(--text-muted)] truncate">
                {workspace?.name || "Workspace"}
              </span>
              <span className="hidden sm:inline text-xs text-[var(--text-muted)]">/</span>
              <h1 className="text-sm font-semibold text-[var(--text-primary)] truncate">
                {title}
              </h1>
              {subtitle && (
                <span className="hidden md:inline text-xs text-[var(--text-muted)] truncate">
                  — {subtitle}
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            {workspace && (
              <Badge variant={workspace.demo_mode ? "warning" : "success"}>
                {workspace.demo_mode ? "Demo Mode" : "Live Mode"}
              </Badge>
            )}
            {actions}
            <div className="relative">
              <button
                onClick={() => setShowNotifs((s) => !s)}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] cursor-pointer"
                title="Notifications"
              >
                <Bell className="h-4 w-4" />
              </button>
              {showNotifs && (
                <div className="absolute right-0 mt-2 w-72 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 shadow-lg z-50">
                  <p className="text-xs font-semibold text-[var(--text-primary)]">Notifications</p>
                  <p className="mt-2 text-xs text-[var(--text-muted)]">
                    {workspace?.demo_mode
                      ? "Demo mode is active. Use 'Simulate Trigger' in Automations to test live DM flows."
                      : "Official Meta webhooks are ready to receive Instagram events."}
                  </p>
                </div>
              )}
            </div>
            <button
              onClick={toggleTheme}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] cursor-pointer"
              title="Toggle light/dark mode"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1400px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
