
import { useEffect, useMemo, useState } from "react";
import { instagramService } from "../../services/instagram.service";
import type {
  InstagramConversation,
  InstagramMessage,
} from "../../types/instagram";
import Loading from "../../components/common/Loading";
import ErrorMessage from "../../components/common/ErrorMessage";
import "./Instagram.css";

type InboxFilter = "all" | "unread";
type LeadFeedbackType = "success" | "info" | "error" | "";

export default function Instagram() {
  const [conversations, setConversations] = useState<InstagramConversation[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [messages, setMessages] = useState<InstagramMessage[]>([]);
  const [reply, setReply] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<InboxFilter>("all");

  const [loading, setLoading] = useState(true);
  const [, setRefreshing] = useState(false);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [creatingLead, setCreatingLead] = useState(false);
  const [leadFeedback, setLeadFeedback] = useState("");
  const [leadFeedbackType, setLeadFeedbackType] =
    useState<LeadFeedbackType>("");
  const [error, setError] = useState("");

  function getCustomerName(conversation?: InstagramConversation) {
    return (
      conversation?.customer_name ||
      (conversation?.customer_username
        ? `@${conversation.customer_username.replace(/^@/, "")}`
        : conversation?.customer_id) ||
      "Instagram Customer"
    );
  }

  function getCustomerUsername(conversation?: InstagramConversation) {
    if (!conversation?.customer_username) return "";

    return `@${conversation.customer_username.replace(/^@/, "")}`;
  }

  function getInitial(name: string) {
    return name?.trim()?.charAt(0)?.toUpperCase() || "I";
  }

  async function loadConversations(isRefresh = false) {
    try {
      if (isRefresh) setRefreshing(true);
      else setLoading(true);

      setError("");

      const data = await instagramService.getConversations();
      setConversations(data);

      if (data.length > 0) {
        setSelectedId((current) =>
          data.some((item) => item.customer_id === current)
            ? current
            : data[0].customer_id
        );
      } else {
        setSelectedId("");
        setMessages([]);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load Instagram conversations"
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  async function loadMessages(conversationId: string) {
    try {
      setMessagesLoading(true);
      setError("");

      const data = await instagramService.getMessages(conversationId);
      setMessages(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load messages");
    } finally {
      setMessagesLoading(false);
    }
  }

  async function connectInstagram() {
    try {
      setConnecting(true);
      setError("");

      const loginUrl = await instagramService.connectAccount();
      window.location.assign(loginUrl);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to start Instagram connection"
      );
      setConnecting(false);
    }
  }

  useEffect(() => {
    void loadConversations();
  }, []);

  useEffect(() => {
    if (selectedId) {
      setLeadFeedback("");
      setLeadFeedbackType("");
      void loadMessages(selectedId);
    }
  }, [selectedId]);

  async function sendReply() {
    const message = reply.trim();

    if (!message || !selectedId || sending) return;

    try {
      setSending(true);
      setError("");

      await instagramService.sendReply(selectedId, { message });
      setReply("");

      await loadMessages(selectedId);
      await loadConversations(true);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to send Instagram reply"
      );
    } finally {
      setSending(false);
    }
  }

  async function createCRMLead() {
    if (!selectedConversation || creatingLead) return;

    try {
      setCreatingLead(true);
      setLeadFeedback("");
      setLeadFeedbackType("");

      const result = await instagramService.createCRMLead(
        selectedConversation.customer_id,
        selectedConversation.customer_name || "Instagram Customer"
      );

      setLeadFeedback(result.message);
      setLeadFeedbackType(result.created ? "success" : "info");
    } catch (err) {
      setLeadFeedback(
        err instanceof Error ? err.message : "Unable to create CRM lead."
      );
      setLeadFeedbackType("error");
    } finally {
      setCreatingLead(false);
    }
  }

  const totalUnread = conversations.reduce(
    (total, item) => total + (item.unread_count || 0),
    0
  );

  const filteredConversations = useMemo(() => {
    return conversations.filter((conversation) => {
      const searchText = search.trim().toLowerCase();

      const matchesSearch =
        (conversation.customer_name || "").toLowerCase().includes(searchText) ||
        (conversation.customer_username || "").toLowerCase().includes(searchText) ||
        conversation.customer_id.toLowerCase().includes(searchText) ||
        (conversation.last_message || "").toLowerCase().includes(searchText);

      const matchesFilter =
        filter === "all" || (conversation.unread_count || 0) > 0;

      return matchesSearch && matchesFilter;
    });
  }, [conversations, search, filter]);

  const selectedConversation = conversations.find(
    (item) => item.customer_id === selectedId
  );

  function formatDate(date: string) {
    const parsed = new Date(date);

    if (Number.isNaN(parsed.getTime())) return "";

    return parsed.toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function formatTime(date: string) {
    const parsed = new Date(date);

    if (Number.isNaN(parsed.getTime())) return "";

    return parsed.toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  if (loading) {
    return <Loading message="Loading Instagram inbox..." />;
  }

  return (
    <section className="instagram-page">
      <header className="instagram-topbar">
        <div className="instagram-brand">
          <div className="instagram-brand-icon">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
            >
              <rect x="3" y="3" width="18" height="18" rx="5" />
              <circle cx="12" cy="12" r="4" />
              <circle cx="17.5" cy="6.5" r="1" fill="currentColor" />
            </svg>
          </div>

          <div>
            <h1>Instagram Inbox</h1>
            <p>Customer conversations and engagement</p>
          </div>
        </div>

        <div className="instagram-topbar-actions">
          <span className="instagram-status">
            <span className="instagram-status-dot" />
            Inbox Ready
          </span>

          <button
            className="instagram-button instagram-button-primary"
            type="button"
            onClick={() => void connectInstagram()}
            disabled={connecting}
          >
            {connecting ? "Connecting..." : "+ Connect Account"}
          </button>
        </div>
      </header>

      {error && (
        <div className="instagram-error">
          <ErrorMessage
            message={error}
            onRetry={() =>
              selectedId
                ? void loadMessages(selectedId)
                : void loadConversations(true)
            }
          />
        </div>
      )}

      <div className="instagram-workspace">
        <aside className="instagram-sidebar">
          <div className="instagram-sidebar-heading">
            <div>
              <h2>Conversations</h2>
              <p>Manage your customer inbox</p>
            </div>

            <span className="instagram-count">{conversations.length}</span>
          </div>

          <div className="instagram-search">
            <span>⌕</span>

            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search name, username or message..."
              aria-label="Search conversations"
            />

            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                aria-label="Clear search"
              >
                ×
              </button>
            )}
          </div>

          <div className="instagram-filter-tabs">
            <button
              type="button"
              className={filter === "all" ? "active" : ""}
              onClick={() => setFilter("all")}
            >
              All <span>{conversations.length}</span>
            </button>

            <button
              type="button"
              className={filter === "unread" ? "active" : ""}
              onClick={() => setFilter("unread")}
            >
              Unread <span>{totalUnread}</span>
            </button>
          </div>

          <div className="instagram-list-label">CUSTOMER MESSAGES</div>

          <div className="instagram-conversation-list">
            {filteredConversations.map((conversation) => (
              <button
                key={conversation.customer_id}
                type="button"
                className={`instagram-conversation ${
                  selectedId === conversation.customer_id ? "active" : ""
                }`}
                onClick={() => setSelectedId(conversation.customer_id)}
              >
                <div className="instagram-avatar">
                  {getInitial(getCustomerName(conversation))}
                </div>

                <div className="instagram-conversation-content">
                  <div className="instagram-conversation-top">
                    <strong>{getCustomerName(conversation)}</strong>

                    <time>{formatTime(conversation.updated_at)}</time>
                  </div>

                  <div className="instagram-conversation-bottom">
                    <span>
                      {getCustomerUsername(conversation) ||
                        conversation.last_message ||
                        "No messages yet"}
                    </span>

                    {conversation.unread_count > 0 && (
                      <span className="instagram-unread-badge">
                        {conversation.unread_count}
                      </span>
                    )}
                  </div>
                </div>
              </button>
            ))}

            {filteredConversations.length === 0 && (
              <div className="instagram-empty-sidebar">
                <div className="instagram-empty-icon">⌕</div>

                <strong>
                  {search
                    ? "No matching conversations"
                    : "No conversations yet"}
                </strong>

                <p>
                  {search
                    ? "Try another search term."
                    : "New Instagram messages will appear here."}
                </p>
              </div>
            )}
          </div>

          <div className="instagram-sidebar-footer">
            <span className="instagram-status-dot" />
            Instagram inbox
            <span>{conversations.length} total</span>
          </div>
        </aside>

        <main className="instagram-chat">
          {selectedId ? (
            <>
              <header className="instagram-chat-header">
                <div className="instagram-chat-profile">
                  <div className="instagram-avatar instagram-avatar-large">
                    {getInitial(getCustomerName(selectedConversation))}
                  </div>

                  <div className="instagram-chat-profile-info">
                    <h3>{getCustomerName(selectedConversation)}</h3>

                    {getCustomerUsername(selectedConversation) && (
                      <span className="instagram-customer-username">
                        {getCustomerUsername(selectedConversation)}
                      </span>
                    )}

                    <p>
                      <span className="instagram-profile-dot" />
                      Instagram Direct Message
                    </p>
                  </div>
                </div>

                <div className="instagram-chat-header-actions">
                  <span
                    className="instagram-info"
                    title={`Instagram customer ID: ${selectedId}`}
                    aria-label={`Instagram customer ID: ${selectedId}`}
                    role="img"
                  >
                    ⓘ
                  </span>

                  <button
                    type="button"
                    className="instagram-button instagram-button-light"
                    onClick={() => void loadMessages(selectedId)}
                    disabled={messagesLoading}
                    title="Reload conversation messages"
                  >
                    <span className={messagesLoading ? "refresh-icon spinning" : ""}>
                      ↻
                    </span>
                    Refresh
                  </button>
                </div>
              </header>

              <div className="instagram-messages">
                {messagesLoading ? (
                  <div className="instagram-chat-loading">
                    Loading messages...
                  </div>
                ) : (
                  <>
                    <div className="instagram-message-date">
                      <span>MESSAGE HISTORY</span>
                    </div>

                    {messages.map((message) => {
                      const outgoing = message.role === "assistant";

                      return (
                        <article
                          key={message.id}
                          className={`instagram-message ${
                            outgoing ? "outgoing" : "incoming"
                          }`}
                        >
                          <span className="instagram-message-author">
                            {outgoing ? "Your business" : getCustomerName(selectedConversation)}
                          </span>

                          <div className="instagram-message-bubble">
                            <p>{message.content}</p>
                          </div>

                          <time>{formatDate(message.created_at)}</time>
                        </article>
                      );
                    })}

                    {messages.length === 0 && (
                      <div className="instagram-empty-chat">
                        <div className="instagram-empty-icon">✉</div>
                        <strong>No messages yet</strong>
                        <p>Start the conversation by sending a reply.</p>
                      </div>
                    )}
                  </>
                )}
              </div>

              <form
                className="instagram-reply"
                onSubmit={(event) => {
                  event.preventDefault();
                  void sendReply();
                }}
              >
                <div className="instagram-reply-box">
                  <textarea
                    value={reply}
                    onChange={(event) => setReply(event.target.value)}
                    placeholder="Write a message to your customer..."
                    maxLength={2000}
                    rows={2}
                    aria-label="Write your Instagram reply"
                  />
                  <div className="instagram-composer-footer">
                    <span>Instagram Direct · {reply.length}/2000</span>
                    <button
                      type="submit"
                      className="instagram-send-button"
                      disabled={!reply.trim() || sending}
                      aria-label={sending ? "Sending message" : "Send message"}
                      title={sending ? "Sending..." : "Send message"}
                    >
                      {sending ? "…" : "➤"}
                    </button>
                  </div>
                </div>
              </form>
            </>
          ) : (
            <div className="instagram-select-conversation">
              <div className="instagram-empty-icon">✉</div>
              <h3>Select a conversation</h3>
              <p>
                Choose a customer from the inbox to view messages and reply.
              </p>
            </div>
          )}
        </main>

        <aside className="instagram-customer-panel">
          <div className="instagram-customer-panel-heading">
            <div>
              <h3>Lead & contact</h3>
              <p>Instagram contact details</p>
            </div>

            <span>CRM</span>
          </div>

          {selectedConversation ? (
            <>
              <div className="instagram-customer-profile">
                <div className="instagram-avatar instagram-customer-avatar">
                  {getInitial(getCustomerName(selectedConversation))}
                </div>

                <h3>{getCustomerName(selectedConversation)}</h3>

                {getCustomerUsername(selectedConversation) && (
                  <p className="instagram-customer-username">
                    {getCustomerUsername(selectedConversation)}
                  </p>
                )}

                <p>Instagram contact</p>

                <span className="instagram-customer-channel">
                  <span className="instagram-profile-dot" />
                  Instagram DM
                </span>
              </div>

              <div className="instagram-customer-section-title">
                CONTACT & CONVERSATION
              </div>

              <div className="instagram-customer-detail">
                <span>Instagram Username</span>
                <strong>
                  {getCustomerUsername(selectedConversation) || "Not available"}
                </strong>
              </div>

              <div className="instagram-customer-detail">
                <span>Instagram Customer ID</span>
                <strong>{selectedConversation.customer_id}</strong>
              </div>

              <div className="instagram-customer-detail">
                <span>Last message</span>
                <strong>
                  {selectedConversation.last_message || "No message preview"}
                </strong>
              </div>

              <div className="instagram-customer-detail">
                <span>Last activity</span>
                <strong>
                  {formatDate(selectedConversation.updated_at) || "Not available"}
                </strong>
              </div>

              <div className="instagram-customer-detail">
                <span>Unread messages</span>
                <strong>{selectedConversation.unread_count || 0}</strong>
              </div>

              <div className="instagram-customer-note">
                <span>✦</span>

                <div>
                  <strong>Customer engagement</strong>
                  <p>
                    Continue the conversation and manage this contact through
                    your CRM.
                  </p>
                </div>
              </div>

              <div className="instagram-create-lead-panel">
                <button
                  type="button"
                  className="instagram-button instagram-button-lead"
                  onClick={() => void createCRMLead()}
                  disabled={creatingLead}
                >
                  {creatingLead ? "Creating Lead..." : "+ Create CRM Lead"}
                </button>

                {leadFeedback ? (
                  <p
                    role="status"
                    aria-live="polite"
                    className={`instagram-lead-feedback ${leadFeedbackType}`}
                  >
                    {leadFeedback}
                  </p>
                ) : (
                  <span>Create or open this customer's CRM lead</span>
                )}
              </div>
            </>
          ) : (
            <div className="instagram-customer-empty">
              Select a conversation to view customer information.
            </div>
          )}
        </aside>
      </div>
    </section>
  );
}
