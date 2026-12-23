export interface User {
  username: string;
  created_at: string;
  totp_enabled: boolean;
}

export interface AppSettings {
  storage_path: string;
  theme: "dark" | "light";
  smtp_host: string | null;
  smtp_port: number | null;
  smtp_username: string | null;
  smtp_password_configured: boolean;
  smtp_use_tls: boolean;
  smtp_from_address: string | null;
  smtp_to_address: string | null;
  graph_tenant_id: string | null;
  graph_client_id: string | null;
  graph_sender_address: string | null;
  graph_client_secret_configured: boolean;
  backup_location: string | null;
  backup_schedule: string | null;
  cloudflare_trust_enabled: boolean;
  remember_device_days: number;
  setup_complete: boolean;
}

export type NotificationType =
  | "fic_updated"
  | "sync_complete"
  | "sync_failed"
  | "auth_required"
  | "storage_low"
  | "fic_unavailable"
  | "scanner_new_works"
  | "audio_ready";

export type Severity = "info" | "warning" | "error" | "success";

export interface Notification {
  id: number;
  type: NotificationType;
  title: string;
  message: string;
  severity: Severity;
  is_read: boolean;
  related_fic_id: number | null;
  email_sent: boolean;
  created_at: string;
}

export interface NotificationPreference {
  notification_type: NotificationType;
  ui_enabled: boolean;
  email_enabled: boolean;
}

export interface Session {
  id: number;
  device_name: string | null;
  is_current: boolean;
  remember_device: boolean;
  created_at: string | null;
  last_used_at: string | null;
  expires_at: string;
}

export interface StorageInfo {
  disk_total_bytes: number;
  disk_used_bytes: number;
  disk_free_bytes: number;
  database_bytes: number;
  storage_used_bytes: number;
  breakdown: {
    fics_html: number;
    fics_epub: number;
    audio: number;
    other: number;
  };
}

export interface StorageWarning {
  warning: string;
  message: string;
  free_bytes: number;
  threshold_percent: number;
}

export interface HealthResponse {
  status: string;
  version: string;
  setup_complete: boolean;
}

export interface AudioJob {
  id: number;
  fic_id: number;
  chapter_id: number;
  audio_type: string;
  voice_short_name: string;
  status: "queued" | "generating" | "complete" | "failed" | "queued_gpu";
  status_message: string | null;
  total_paragraphs: number | null;
  completed_paragraphs: number;
  started_at: string;
  completed_at: string | null;
}

export interface AudioCacheInfo {
  cached: boolean;
  paragraph_count?: number;
  voice_short_name?: string;
  audio_type?: string;
}

export interface EdgeTTSVoice {
  short_name: string;
  friendly_name: string;
  locale: string;
  gender: string;
}

export interface AudioStorageInfo {
  total_bytes: number;
  budget_mb: number;
  utilization_pct: number;
  cached_chapters: number;
  config: {
    max_budget_mb: number;
    cache_ttl_days: number;
    favourite_retention_permanent: boolean;
  };
}

export interface AudioCacheSummary {
  fic_id: number;
  fic_title: string;
  chapter_count: number;
  entry_count: number;
  audio_types: Record<string, number>;
  total_bytes: number;
}

export interface DialogueAttribution {
  paragraph_index: number;
  segment_type:
    | "narration"
    | "male_dialogue"
    | "female_dialogue"
    | "unknown_dialogue";
  speaker_name: string | null;
  character_id: number | null;
  is_manual_edit: boolean;
}

export interface GenderedVoiceConfig {
  fic_id: number | null;
  narrator_voice: string;
  male_voice: string;
  female_voice: string;
  unknown_voice: string | null;
}

export interface ChapterNlpStatus {
  chapter_id: number;
  status: "pending" | "processing" | "complete" | "failed";
  engine: string;
  error_message: string | null;
  processed_at: string | null;
}

export interface VoiceProfileClip {
  id: number;
  clip_path: string;
  clip_duration_seconds: number;
  clip_order: number;
  original_filename: string | null;
  created_at: string | null;
}

export interface VoiceProfile {
  id: number;
  name: string;
  reference_clip_path: string;
  clip_duration_seconds: number;
  total_clip_duration: number;
  clip_count: number;
  clips: VoiceProfileClip[];
  source_type: "upload" | "demucs" | "game_extract";
  source_metadata: string | null;
  temperature: number;
  repetition_penalty: number;
  top_k: number;
  top_p: number;
  speed: number;
  gpt_cond_len: number;
  cleanup_voice: boolean;
  seed: number | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface GPUConfig {
  mode: "disabled" | "local_cpu" | "remote_gpu";
  worker_url: string | null;
  api_key: string | null;
  last_health_check: string | null;
  last_health_status: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface GPUHealthResult {
  status: string;
  mode: string;
  error?: string;
}

export interface GPUJobQueueEntry {
  id: number;
  audio_job_id: number;
  fic_id: number;
  chapter_id: number;
  status: string;
  status_message: string | null;
  paragraphs_total: number | null;
  paragraphs_completed: number;
  voice_profiles_needed: number[];
  created_at: string | null;
  completed_at: string | null;
}

export interface CharacterVoiceAssignment {
  character_id: number;
  character_name: string;
  gender: string | null;
  voice_profile_id: number | null;
  voice_profile_name: string | null;
  fic_count?: number;
}

export interface CharacterReadiness {
  gpu_available: boolean;
  gpu_status: string;
  mode: string;
  characters_in_chapter: Array<{
    character_id: number;
    name: string;
    has_voice_profile: boolean;
    voice_profile_name: string | null;
    fallback: string | null;
  }>;
  profiles_needed: number;
  profiles_assigned: number;
  can_generate: boolean;
  reason?: string;
}
