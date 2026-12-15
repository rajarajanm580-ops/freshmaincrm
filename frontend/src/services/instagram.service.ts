
import { apiRequest } from "./api";

import type {
  InstagramConversation,
  InstagramConversationsResponse,
  InstagramMessagesResponse,
  InstagramMessage,
  SendInstagramMessageRequest,
  SendInstagramMessageResponse,
} from "../types/instagram";

interface InstagramLoginUrlResponse {
  status: string;
  login_url: string;
}

export interface InstagramLeadCreateResponse {
  created: boolean;
  message: string;
  lead: {
    id: number;
    customer_id: string;
    customer_name: string | null;
    lead_status: string;
  };
}

export const instagramService = {
  async connectAccount(): Promise<string> {
    const response = await apiRequest<InstagramLoginUrlResponse>(
      "/api/v1/crm/instagram/login-url",
      { method: "POST" }
    );

    if (!response.login_url) {
      throw new Error("Instagram login URL was not returned.");
    }

    return response.login_url;
  },

  async getConversations(): Promise<InstagramConversation[]> {
    const response = await apiRequest<InstagramConversationsResponse>(
      "/api/v1/messages/"
    );

    return response.conversations ?? [];
  },

  async getMessages(
    conversationId: string
  ): Promise<InstagramMessage[]> {
    const response = await apiRequest<InstagramMessagesResponse>(
      `/api/v1/messages/${encodeURIComponent(conversationId)}`
    );

    return response.messages ?? [];
  },

  async sendReply(
    conversationId: string,
    payload: SendInstagramMessageRequest
  ): Promise<SendInstagramMessageResponse> {
    return apiRequest<SendInstagramMessageResponse>(
      `/api/v1/messages/${encodeURIComponent(conversationId)}`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  async createCRMLead(
    customerId: string,
    customerName: string
  ): Promise<InstagramLeadCreateResponse> {
    return apiRequest<InstagramLeadCreateResponse>(
      "/api/v1/leads/instagram",
      {
        method: "POST",
        body: JSON.stringify({
          customer_id: customerId,
          customer_name: customerName,
        }),
      }
    );
  },
};
