
export type QuotationStatus =
  | "DRAFT"
  | "SENT"
  | "ACCEPTED"
  | "REJECTED"
  | "EXPIRED";

export interface Quotation {
  id: number;
  quotation_number: string;
  lead_id: number;
  customer_id: string;
  customer_name: string | null;
  contact_number: string | null;
  property_id: number;
  property_name: string;
  property_type: string | null;
  property_location: string | null;
  property_price: number;
  additional_charges: number;
  discount: number;
  total_amount: number;
  status: QuotationStatus;
  valid_until: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface QuotationsResponse {
  total: number;
  quotations: Quotation[];
}

export interface CreateQuotationRequest {
  lead_id: number;
  property_id: number;
  additional_charges: number;
  discount: number;
  valid_until: string | null;
  notes: string | null;
}

export interface UpdateQuotationStatusRequest {
  status: QuotationStatus;
}
