export type ScoreComponents = Record<string, number>;

export type Urgency = {
  value: number;
  components?: {
    days_left?: number;
    type_weight?: number;
    load?: number;
    [key: string]: number | undefined;
  };
  computed_at?: string;
};

export type DeadlineItem = {
  id: string;
  title: string;
  type: string;
  due_at?: string | null;
  date?: string | null;
  source_type?: string | null;
  source_id?: string | null;
  source_name?: string | null;
  urgency?: Urgency | number | null;
  reasons?: string[];
  why_urgent?: string[];
};

export type RankedItem = {
  id: string;
  title: string;
  type?: string;
  kind?: string;
  description?: string;
  starts_at?: string | null;
  date?: string | null;
  deadline_at?: string | null;
  registration_deadline?: string | null;
  score?: number;
  components?: ScoreComponents;
  reasons?: string[];
  why_you?: string[];
  is_registered?: boolean;
  is_tracked?: boolean;
  registered?: boolean;
  tracked?: boolean;
  status?: string;
};

export type DashboardData = {
  user?: { name?: string; skills?: string[]; interests?: string[] };
  profile?: { name?: string; skills?: string[]; interests?: string[] };
  deadlines?: DeadlineItem[];
  events?: RankedItem[];
  opportunities?: RankedItem[];
  meta?: { computed_at?: string; weights?: Record<string, number> };
};

export type TeamPeer = {
  id?: string;
  name: string;
  score?: number;
  gain?: number;
  covers?: string[];
  covered_skills?: string[];
  reason?: string;
  reasons?: string[];
};

export type TeamSuggestion = {
  target_id?: string;
  peers: TeamPeer[];
  covered_skills: string[];
  missing_skills: string[];
  gains?: Record<string, number>;
  message?: string;
};

export type AssistantCitation = {
  type: string;
  id: string;
  name: string;
  date?: string | null;
};

export type AssistantCard = {
  id: string;
  title: string;
  type?: string;
  kind?: string;
  score?: number;
  reasons?: string[];
  date?: string | null;
  due_at?: string | null;
};

export type AssistantResponse = {
  answer_text: string;
  mode: 'live' | 'fallback' | 'cached' | string;
  citations?: AssistantCitation[];
  cards?: AssistantCard[];
};
