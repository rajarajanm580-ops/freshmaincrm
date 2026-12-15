export interface FollowUp {
  id: number;
  lead_id?: number;
  follow_up_date?: string;
  due_date?: string;
  notes?: string;
  status?: string;
  created_at?: string;
}

export interface CreateFollowUpRequest {
  lead_id: number;
  due_date: string;
  notes: string;
}