export type LeadStatus =
  | "NEW"
  | "CONTACTED"
  | "QUALIFIED"
  | "SITE_VISIT"
  | "NEGOTIATION"
  | "BOOKED"
  | "LOST";

export interface Lead {
  id: number;
  customer_id: string;
  customer_name: string;
  interested_service: string;
  budget: string | null;
  preferred_location: string | null;
  contact_number: string | null;
  requirements: string[];
  team_size: number | null;
  daily_enquiries: number | null;
  current_crm: string | null;
  required_features: string[];
  expected_timeline: string | null;
  lead_status: LeadStatus;
}
export interface LeadsResponse {
  total: number;
  leads: Lead[];
}

export interface UpdateLeadStatusRequest {
  status: LeadStatus;
}