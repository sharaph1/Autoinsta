export interface User {
  id: string;
  email: string;
  full_name: string;
  onboarding_completed: boolean;
  avatar_url?: string | null;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  demo_mode: boolean;
  timezone: string;
}

export interface InstagramAccount {
  id: string;
  ig_user_id: string;
  username: string;
  name?: string | null;
  account_type: string;
  followers_count: number;
  is_connected: boolean;
  is_demo: boolean;
  connected_at: string;
  token_expires_at?: string | null;
}

export interface Automation {
  id: string;
  name: string;
  description?: string | null;
  trigger_type: "comment_to_dm" | "story_reply" | "keyword_dm" | "welcome_message" | "link_delivery";
  match_type: "exact" | "contains" | "starts_with" | "any";
  keywords: string[];
  target_post_scope: "all" | "specific";
  target_post_id?: string | null;
  comment_reply_enabled: boolean;
  comment_reply_text?: string | null;
  dm_message: string;
  dm_link_url?: string | null;
  dm_link_label?: string | null;
  is_active: boolean;
  is_draft: boolean;
  runs_count: number;
  dms_sent_count: number;
  leads_captured_count: number;
  has_workflow: boolean;
  created_at: string;
  updated_at: string;
}

export interface Tag {
  id: string;
  name: string;
  color: string;
}

export interface Contact {
  id: string;
  ig_scoped_id: string;
  username: string;
  full_name?: string | null;
  email?: string | null;
  lead_source: string;
  first_interaction_at: string;
  last_interaction_at: string;
  conversation_id?: string | null;
  conversation_status: string;
  tags: Tag[];
}

export interface Message {
  id: string;
  direction: "inbound" | "outbound";
  sender_type: "contact" | "automation" | "agent";
  content: string;
  link_url?: string | null;
  delivery_status: string;
  automation_id?: string | null;
  created_at: string;
}

export interface Conversation {
  id: string;
  status: "open" | "resolved" | "snoozed";
  is_automated: boolean;
  unread_count: number;
  last_message_preview?: string | null;
  last_message_at: string;
  window_expires_at?: string | null;
  contact: {
    id: string;
    username: string;
    full_name?: string | null;
    email?: string | null;
    lead_source: string;
    first_interaction_at: string;
    last_interaction_at: string;
    tags: Tag[];
  } | null;
  messages?: Message[];
}

export interface AnalyticsOverview {
  kpis: {
    total_dms_sent: number;
    conversations_initiated: number;
    leads_captured: number;
    active_automations: number;
    success_rate: number;
    total_runs: number;
  };
  chart: { date: string; dms_sent: number; leads_captured: number }[];
  trigger_breakdown: { trigger: string; runs: number }[];
  top_automations: {
    id: string;
    name: string;
    trigger_type: string;
    runs_count: number;
    dms_sent_count: number;
    leads_captured_count: number;
    is_active: boolean;
  }[];
  recent_activity: {
    id: string;
    automation_id: string;
    trigger_source: string;
    status: string;
    username: string;
    started_at: string;
  }[];
  recent_conversations: {
    id: string;
    username: string;
    full_name?: string | null;
    preview?: string | null;
    is_automated: boolean;
    last_message_at: string;
  }[];
  instagram_status: {
    connected: boolean;
    is_demo: boolean;
    username?: string | null;
    followers_count: number;
  };
}
