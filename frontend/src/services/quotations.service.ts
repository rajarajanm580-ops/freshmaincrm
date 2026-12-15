
import { apiRequest } from "./api";

import type {
  Quotation,
  QuotationsResponse,
  CreateQuotationRequest,
  UpdateQuotationStatusRequest,
  QuotationStatus,
} from "../types/quotation";

export const quotationsService = {
  async getAll(): Promise<QuotationsResponse> {
    return apiRequest<QuotationsResponse>(
      "/api/v1/quotations/"
    );
  },

  async getById(id: number): Promise<Quotation> {
    return apiRequest<Quotation>(
      `/api/v1/quotations/${id}`
    );
  },

  async create(
    payload: CreateQuotationRequest
  ): Promise<Quotation> {
    return apiRequest<Quotation>(
      "/api/v1/quotations/",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  async updateStatus(
    id: number,
    status: QuotationStatus
  ): Promise<Quotation> {
    const payload: UpdateQuotationStatusRequest = { status };

    return apiRequest<Quotation>(
      `/api/v1/quotations/${id}/status`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      }
    );
  },
};
