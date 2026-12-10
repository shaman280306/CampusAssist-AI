export interface UserProfile {
  full_name: string;
  institution: string;
  course_program: string;
  department: string;
  academic_level: string;
  areas_of_interest: string[];
  learning_style: string;
  timezone: string;
  theme: "dark" | "light";
  onboarded: boolean;
}

export interface UserAccount {
  id: string;
  email: string;
  role: "student" | "researcher" | "faculty" | "admin";
  is_verified: boolean;
  created_at: string;
  profile: UserProfile;
}

export interface WorkspaceItem {
  id: string;
  name: string;
  description: string;
  is_default: boolean;
  is_owner: boolean;
  document_count: number;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  workspace_id: string;
  filename: string;
  file_size: number;
  sha256_hash: string;
  page_count: number;
  chunk_count: number;
  collection_name: string;
  status: string;
  error_message?: string | null;
  job_stage?: string;
  created_at: string;
}

export interface CitationItem {
  document_id?: string | null;
  filename: string;
  page_number?: number | null;
  snippet: string;
  relevance_score?: number | null;
  rank_order: number;
}

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  query_category: string;
  evidence_status:
    | "DOCUMENT VERIFIED"
    | "GENERAL ACADEMIC GUIDANCE"
    | "INSUFFICIENT DOCUMENT EVIDENCE"
    | "N/A";
  followups: string[];
  citations: CitationItem[];
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  workspace_id: string;
  title: string;
  mode: "smart" | "strict";
  question_count: number;
  created_at: string;
  updated_at: string;
}

export type ModuleKey =
  | "overview"
  | "assistant"
  | "campusmind"
  | "documents"
  | "studyforge"
  | "research"
  | "radar"
  | "graph"
  | "lineage"
  | "workspaces"
  | "productivity"
  | "settings"
  | "admin";
