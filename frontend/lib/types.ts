export type ThemeMode = "light" | "dark" | "system";
export type PaceMode = "normal" | "slow";

export interface AIAuthor {
  id: string;
  key?: string;
  name: string;
  emoji: string;
  style?: string;
  is_ai: true;
  label?: string;
  is_host?: boolean;
  long_term?: boolean;
}

export interface PostCover {
  emoji?: string;
  gradient?: string[];
  pattern?: string;
  label?: string;
}

export interface Counts {
  likes_ai: number;
  likes_real: number;
  comments_ai: number;
  comments_real: number;
}

export interface PostCardData {
  id: string;
  type: string;
  title: string;
  summary: string;
  key_point: string;
  cover: PostCover;
  topic: string;
  domain: string;
  difficulty: number;
  learn_goal: string;
  author: AIAuthor;
  tags: string[];
  counts: Counts;
  liked: boolean;
  collected: boolean;
  reason: string;
  ai: { generated: boolean; provider: string; model: string; label: string };
  published_at: string | null;
}

export interface LearningPulse {
  focus_topic: string;
  pace: "fast" | "balanced" | "deep";
  pace_label: string;
  difficulty_target: number;
  difficulty_base: number;
  signal_count: number;
  skip_count: number;
  deep_count: number;
  exploration: boolean;
  summary: string;
  interests: Record<string, number>;
  type_affinity: Record<string, number>;
  confidence: "low" | "medium" | "high";
  hint: string;
  mastery_note: string;
}

export interface ScrollSignal {
  postId: string;
  visibleMs: number;
  maxRatio: number;
  opened: boolean;
  position: number;
  scrollSpeed: number;
}

export interface SignalItemPayload {
  post_id: string;
  visible_ms: number;
  max_ratio: number;
  opened: boolean;
  position: number;
  scroll_speed: number;
}

export interface Quiz {
  question: string;
  options: string[];
  answer: number;
  explanation: string;
}

export interface MasterySnippet {
  score: number;
  evidence_level: string;
  next_review_at: string | null;
}

export interface KnowledgeNode {
  id: string;
  slug: string;
  name: string;
  domain: string;
  summary: string;
  difficulty: number;
  quiz?: Quiz | null;
  mastery?: MasterySnippet | null;
}

export interface Source {
  id: string;
  title: string;
  url: string;
  publisher: string;
  credibility: string;
  note: string;
  domain: string;
  verification_status: "unverified" | "reachable" | "blocked" | "unreachable";
  http_status: number | null;
  verified_at: string | null;
  verification_error: string;
}

export interface PostDetailData extends PostCardData {
  body: string;
  core_points: string[];
  prerequisites: string[];
  discussion_question: string;
  sources: Source[];
  knowledge_nodes: KnowledgeNode[];
}

export interface CommentAuthor {
  id?: string;
  display_name: string;
  avatar_seed?: string;
  is_ai: boolean;
  is_anonymous?: boolean;
}

export interface CommentData {
  id: string;
  post_id: string;
  parent_id: string | null;
  root_id: string | null;
  depth: number;
  body: string;
  is_ai: boolean;
  persona: AIAuthor | null;
  author: CommentAuthor;
  provider: string;
  model: string;
  created_at: string;
  replies: CommentData[];
}

export interface TopicCount {
  topic: string;
  count: number;
}

export interface AIMode {
  provider: string;
  offline: boolean;
  label: string;
  model?: string;
}

export interface FeedResponse {
  items: PostCardData[];
  next_cursor: string | null;
  topics: TopicCount[];
  ai: AIMode;
  pulse: LearningPulse;
  active_topic: string | null;
  user?: { display_name: string };
}

export interface UserProfileData {
  display_name: string;
  avatar_seed: string;
  goal: string | null;
  level: string;
  ai_tone: string;
  text_scale: number;
  pace_mode: PaceMode;
  onboarded: boolean;
  streak_days: number;
  last_active_date: string | null;
}

export interface PersonaSettings {
  [key: string]: { enabled?: boolean; tone?: string } | boolean | undefined;
}

export interface ProfilePayload {
  id: string;
  handle: string;
  role: string;
  is_anonymous: boolean;
  email: string | null;
  account_type: "anonymous" | "email" | "local";
  email_verified: boolean;
  legal_acceptances: Record<string, string>;
  profile: UserProfileData;
  preferences: {
    topics: string[];
    persona_settings: PersonaSettings;
    notification_settings: Record<string, boolean>;
    theme: ThemeMode;
    active_topic: string | null;
  };
  stats: { active_nodes: number; events: number };
}

export interface MasteryItem {
  node_id: string;
  slug: string;
  name: string;
  domain: string;
  summary: string;
  difficulty: number;
  score: number;
  evidence_level: string;
  attempts: number;
  correct: number;
  streak: number;
  last_studied_at: string | null;
  next_review_at: string | null;
}

export interface DashboardData {
  profile: {
    display_name: string;
    avatar_seed: string;
    goal: string | null;
    level: string;
    streak_days: number;
    text_scale: number;
    pace_mode: PaceMode;
  };
  preferences: {
    topics: string[];
    theme: ThemeMode;
    persona_settings: PersonaSettings;
  };
  stats: {
    active_nodes: number;
    mastered_nodes: number;
    due_reviews: number;
    events: number;
    streak_days: number;
  };
  mastery: MasteryItem[];
  due_reviews: MasteryItem[];
  graph: {
    nodes: Array<{
      id: string;
      slug: string;
      name: string;
      domain: string;
      difficulty: number;
      score: number;
      evidence_level: string;
    }>;
    edges: Array<{ from: string; to: string; relation: string }>;
  };
  plan_nodes: MasteryItem[];
  recent_events: Array<{
    id: string;
    type: string;
    post_id: string | null;
    node_id: string | null;
    payload: Record<string, unknown>;
    created_at: string;
  }>;
  collections: PostCardData[];
}

export interface GoalResponse {
  goal: string;
  covered: boolean;
  domain: string;
  reason: string;
  suggestions: string[];
  nodes: MasteryItem[];
  posts: PostCardData[];
  ai: { provider: string; offline: boolean; model: string };
  message: string;
}

export interface QuizResponse {
  correct: boolean;
  answer_index: number;
  explanation: string;
  level?: number;
  tier_count?: number;
  next_level?: number | null;
  wrong_reason?: string;
  retry_hint?: string;
  consecutive_wrong?: number;
  easier_level?: number;
  support?: { node: { slug: string; name: string } | null; reason: string } | null;
  mastery: {
    node_id: string;
    slug: string;
    name: string;
    score: number;
    evidence_level: string;
    streak: number;
    next_review_at: string | null;
  };
  message: string;
}

export interface NotificationItem {
  id: string;
  type: string;
  title: string;
  body: string;
  link: string;
  read: boolean;
  created_at: string;
}

export interface PersonaItem extends AIAuthor {
  enabled: boolean;
  memory?: {
    interaction_count: number;
    topics: string[];
    recent_points: string[];
    summary: string;
    last_post_id: string | null;
  } | null;
}

export interface MaterialSummary {
  id: string;
  title: string;
  topic: string;
  source_type: string;
  original_filename: string;
  char_count: number;
  lesson_count: number;
  card_count: number;
  completed_lessons: number;
  progress: number;
  status: string;
  created_at: string;
}

export interface MaterialLessonData {
  id: string;
  position: number;
  title: string;
  content: string;
  summary: string;
  completed: boolean;
  completed_at: string | null;
}

export interface MaterialDetailData extends MaterialSummary {
  lessons: MaterialLessonData[];
}

export interface PersonaRelationship {
  a: { id: string; name: string; emoji: string };
  b: { id: string; name: string; emoji: string };
  interactions: number;
  affinity: number;
  label: string;
  last_topic: string;
  summary: string;
}

export interface AdminStats {
  window_days: number;
  counts: {
    users: number;
    posts: number;
    comments: number;
    learning_events: number;
    ai_calls: number;
    open_reports: number;
  };
  ai: {
    provider: string;
    model: string;
    offline: boolean;
    tokens_in: number;
    tokens_out: number;
    cost_usd: number;
    success_rate: number;
    daily_cost_usd: number;
    daily_budget_usd: number;
    by_task: Record<string, { calls: number; cost_usd: number; tokens: number }>;
  };
}
