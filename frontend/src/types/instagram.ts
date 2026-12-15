export interface InstagramConversation {
  customer_id: string;
  customer_name: string;
  customer_username: string | null;
  last_message: string;
  updated_at: string;
  unread_count: number;
}

export interface InstagramConversationsResponse {
  conversations: InstagramConversation[];
}

export interface InstagramMessage {
  id: number;
  role: string;
  content: string;
  created_at: string;
}

export interface InstagramMessagesResponse {
  messages: InstagramMessage[];
}

export interface SendInstagramMessageRequest {
  message: string;
}

export interface SendInstagramMessageResponse {
  success: boolean;
  message: string;
}