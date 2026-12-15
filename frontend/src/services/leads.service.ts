
import { apiRequest } from "./api";

import type {
  Lead,
  LeadsResponse,
  LeadStatus,
  UpdateLeadStatusRequest,
} from "../types/lead";

export const leadsService = {
  async getAll(): Promise<LeadsResponse | Lead[]> {
    return apiRequest<LeadsResponse | Lead[]>("/api/v1/leads/");
  },

  async getById(customerId: string): Promise<Lead> {
    return apiRequest<Lead>(
      `/api/v1/leads/${encodeURIComponent(customerId)}`
    );
  },

  async getByStatus(status: LeadStatus): Promise<Lead[]> {
    return apiRequest<Lead[]>(
      `/api/v1/leads/status/${status}`
    );
  },

  async updateStatus(
    customerId: string,
    status: LeadStatus
  ): Promise<unknown> {
    const payload: UpdateLeadStatusRequest = { status };

    return apiRequest(
      `/api/v1/leads/${encodeURIComponent(customerId)}/status`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      }
    );
  },
};
