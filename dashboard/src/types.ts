export interface Stats {
  total_messages: number;
  ai_replies: number;
  avg_score: number;
  low_score_warnings: number;
}

export interface MessageLog {
  id: number;
  user_openid: string;
  user_message: string;
  ai_reply: string;
  is_keyword_reply: number;
  score_accuracy: number;
  score_politeness: number;
  score_total: number;
  score_reason: string;
  need_intervention: number;
  created_at: string;
}

export interface KeywordRule {
  keywords: string[];
  reply: string;
  mode: "exact" | "fuzzy";
  enabled: boolean;
}
