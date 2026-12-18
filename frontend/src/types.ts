export interface Evidence {
  id: number;
  name: string;
  description: string | null;
  scrambled_word: string;
  decrypted: boolean;
  hint: string;
}

export interface Suspect {
  id: number;
  name: string;
  description: string;
  alibi: string;
  threat_level: number;
}

export interface Case {
  id: number;
  title: string;
  theme: string;
  backstory: string;
  suspects: Suspect[];
  evidence: Evidence[];
  cover_image_url?: string | null;
}

export interface UserProfile {
  detective_name: string;
  avatar_id: string;
  profile_complete: number;
  rating?: number;
  cases_solved?: number;
  cases_failed?: number;
}

export interface CaseResolution {
  success: boolean;
  narrative: string;
  accused_suspect_id?: number | null;
  attempts?: number;
}

export interface TruthReveal {
  name: string;
  description: string;
  alibi: string;
}

export interface ChatMessage {
  role: "user" | "suspect";
  text: string;
}
