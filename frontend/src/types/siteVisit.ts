export interface SiteVisit {
  id: number;
  lead_id?: number;
  property_id?: number;
  project_id?: number;
  visit_date?: string;
  appointment_date?: string;
  status?: string;
  notes?: string;
}

export interface CreateSiteVisitRequest {
  lead_id: number;
  property_id: number;
  appointment_date: string;
}