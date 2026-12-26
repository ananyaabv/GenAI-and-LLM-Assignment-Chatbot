import React, { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bell,
  Menu,
  Send,
  ShieldCheck,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import ChatSidebar from "./components/ChatSidebar";
import MessageBubble from "./components/MessageBubble";
import VerifyTokenModal from "./components/VerifyTokenModal";
import WelcomeScreen from "./components/WelcomeScreen";
import {
  deleteConversation,
  fetchConversationHistory,
  fetchConversations,
  fetchHealth,
  sendChatMessage,
  verifyPatientToken,
} from "./services/api";
import { createQueueSocket, QUEUE_EVENT_NAMES } from "./services/socket";

const SESSION_KEY = "queue_cure_session";
const NOTIF_PREF_KEY = "queue_cure_notifications";

function isJwtExpired(token) {
  if (!token) return true;
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return true;
    const payload = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
    if (!payload.exp) return false;
    return payload.exp * 1000 <= Date.now();
  } catch {
    return true;
  }
}

function loadStoredSession() {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed?.access_token || isJwtExpired(parsed.access_token)) {
      localStorage.removeItem(SESSION_KEY);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [verifyOpen, setVerifyOpen] = useState(false);
  const [verifyLoading, setVerifyLoading] = useState(false);
  const [verifyError, setVerifyError] = useState("");

  const [session, setSession] = useState(loadStoredSession);
  const [conversations, setConversations] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [health, setHealth] = useState({ status: "checking", database: "checking", gemini: "checking" });

  const [socketConnected, setSocketConnected] = useState(false);
  const [notificationsEnabled, setNotificationsEnabled] = useState(() => {
    try {
      const saved = localStorage.getItem(NOTIF_PREF_KEY);
      return saved === null ? true : saved === "true";
    } catch {
      return true;
    }
  });
  const [toast, setToast] = useState(null);

  const seenEventIdsRef = useRef(new Set());
  const socketRef = useRef(null);
  const messagesEndRef = useRef(null);
  const composerRef = useRef(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, isSending, scrollToBottom]);

  // Check backend health on mount
  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch(() => {
        if (active) {
          setHealth({ status: "offline", database: "unavailable", gemini: "unavailable" });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  // Load saved conversations whenever session changes
  const refreshConversations = useCallback(async () => {
    try {
      const list = await fetchConversations(session?.access_token);
      setConversations(Array.isArray(list) ? list : []);
    } catch {
      setConversations([]);
    }
  }, [session?.access_token]);

  useEffect(() => {
    refreshConversations();
  }, [refreshConversations]);

  // Socket.IO lifecycle with reconnection & event deduplication
  useEffect(() => {
    const socket = createQueueSocket(session?.access_token);
    socketRef.current = socket;

    const handleConnect = () => {
      setSocketConnected(true);
      if (session?.access_token && session?.verified_token_ids?.length) {
        session.verified_token_ids.forEach((tokId) => {
          socket.emit("subscribe_token", {
            token_id: tokId,
            access_token: session.access_token,
          });
        });
      }
    };

    const handleDisconnect = () => {
      setSocketConnected(false);
    };

    socket.on("connect", handleConnect);
    socket.on("disconnect", handleDisconnect);

    const handleQueueEvent = (payload) => {
      if (!payload || !payload.message) return;
      if (payload.event_id) {
        if (seenEventIdsRef.current.has(payload.event_id)) return;
        seenEventIdsRef.current.add(payload.event_id);
      }

      setMessages((prev) => [
        ...prev,
        {
          message_id: payload.event_id || `evt-${Date.now()}`,
          role: "event",
          content: payload.message,
          timestamp: payload.timestamp || new Date().toISOString(),
        },
      ]);

      if (notificationsEnabled) {
        setToast({ id: payload.event_id || Date.now(), text: payload.message });
      }
    };

    QUEUE_EVENT_NAMES.forEach((eventName) => {
      socket.on(eventName, handleQueueEvent);
    });

    return () => {
      QUEUE_EVENT_NAMES.forEach((eventName) => socket.off(eventName, handleQueueEvent));
      socket.off("connect", handleConnect);
      socket.off("disconnect", handleDisconnect);
      socket.disconnect();
    };
  }, [session?.access_token, session?.verified_token_ids, notificationsEnabled]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 6000);
    return () => clearTimeout(timer);
  }, [toast]);

  const handleToggleNotifications = () => {
    setNotificationsEnabled((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(NOTIF_PREF_KEY, String(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const handleSend = useCallback(
    async (textOverride = null, options = {}) => {
      const text = (textOverride !== null ? textOverride : input).trim();
      if (!text || isSending) return;

      // Special quick action: toggle notification preference directly
      if (text.toLowerCase() === "notify me when my turn is close") {
        setNotificationsEnabled(true);
        try {
          localStorage.setItem(NOTIF_PREF_KEY, "true");
        } catch {
          // ignore
        }
        setMessages((prev) => [
          ...prev,
          {
            message_id: `u-${Date.now()}`,
            role: "user",
            content: text,
            timestamp: new Date().toISOString(),
          },
          {
            message_id: `a-${Date.now() + 1}`,
            role: "assistant",
            content:
              "In-app queue alerts are now **ON**. I'll notify you right here in this chat whenever your queue position changes or your token is called.\n\n*(Note: Alerts are delivered in-app only; SMS and WhatsApp notifications are not enabled.)*",
            sources: ["In-App Alert Preferences"],
            suggestions: ["Track my token", "Check waiting time"],
            timestamp: new Date().toISOString(),
          },
        ]);
        setInput("");
        return;
      }

      if (!options.skipUserAppend) {
        const userMsg = {
          message_id: `local-u-${Date.now()}`,
          role: "user",
          content: text,
          timestamp: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, userMsg]);
        setInput("");
      }

      setIsSending(true);
      if (session?.access_token && isJwtExpired(session.access_token)) {
        setSession(null);
        try {
          localStorage.removeItem(SESSION_KEY);
        } catch {
          // ignore
        }
        setToast({
          id: Date.now(),
          text: "Your verification session expired. Please verify your token again for live updates.",
        });
      }
      const activeAccessToken =
        session?.access_token && !isJwtExpired(session.access_token)
          ? session.access_token
          : null;

      try {
        const result = await sendChatMessage({
          message: text,
          conversationId,
          tokenId: options.tokenId || null,
          accessToken: activeAccessToken,
        });

        setConversationId(result.conversation_id);
        setMessages((prev) => [
          ...prev,
          {
            message_id: `local-a-${Date.now()}`,
            role: "assistant",
            content: result.response,
            intent: result.intent,
            data_status: result.data_status,
            queue_data: result.queue_data,
            available_tokens: result.available_tokens,
            sources: result.sources,
            suggestions: result.suggestions,
            ai_provider: result.ai_provider,
            timestamp: result.timestamp || new Date().toISOString(),
          },
        ]);

        // Ensure socket subscribes to verified token updates
        if (result.queue_data?.token_id && socketRef.current && session?.access_token) {
          socketRef.current.emit("subscribe_token", {
            token_id: result.queue_data.token_id,
            access_token: session.access_token,
          });
        }

        refreshConversations();
      } catch (err) {
        setMessages((prev) => [
          ...prev,
          {
            message_id: `err-${Date.now()}`,
            role: "assistant",
            error: true,
            failedPrompt: text,
            content:
              err?.message ||
              "I'm unable to reach Queue Cure AI right now. Please try again shortly or contact the clinic reception.",
            timestamp: new Date().toISOString(),
          },
        ]);
      } finally {
        setIsSending(false);
        composerRef.current?.focus();
      }
    },
    [input, isSending, conversationId, session?.access_token, refreshConversations]
  );

  const handleRegenerate = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (!lastUser) return;
    handleSend(lastUser.content, { skipUserAppend: true });
  };

  const handleRetry = (errorMsg) => {
    if (!errorMsg?.failedPrompt) return;
    setMessages((prev) => prev.filter((m) => m.message_id !== errorMsg.message_id));
    handleSend(errorMsg.failedPrompt, { skipUserAppend: true });
  };

  const handleSelectToken = (tokenId) => {
    handleSend(`Check status for token ${tokenId}`, { tokenId });
  };

  const handleNewChat = () => {
    setConversationId(null);
    setMessages([]);
    setSidebarOpen(false);
    composerRef.current?.focus();
  };

  const handleClearCurrent = async () => {
    if (conversationId) {
      try {
        await deleteConversation(conversationId, session?.access_token);
      } catch {
        // Ignore if not persisted yet
      }
    }
    setConversationId(null);
    setMessages([]);
    refreshConversations();
    setSidebarOpen(false);
  };

  const handleSelectConversation = async (id) => {
    try {
      const history = await fetchConversationHistory(id, session?.access_token);
      setConversationId(history.conversation_id);
      setMessages(history.messages || []);
      setSidebarOpen(false);
    } catch (err) {
      setToast({ id: Date.now(), text: err?.message || "Unable to load that conversation." });
    }
  };

  const handleDeleteConversation = async (id) => {
    try {
      await deleteConversation(id, session?.access_token);
      if (id === conversationId) {
        setConversationId(null);
        setMessages([]);
      }
      refreshConversations();
    } catch (err) {
      setToast({ id: Date.now(), text: err?.message || "Unable to delete that conversation." });
    }
  };

  const handleVerifyToken = async ({ tokenId, verificationCode }) => {
    setVerifyLoading(true);
    setVerifyError("");
    try {
      const result = await verifyPatientToken({ tokenId, verificationCode });
      setSession(result);
      try {
        localStorage.setItem(SESSION_KEY, JSON.stringify(result));
      } catch {
        // ignore storage errors
      }
      setVerifyOpen(false);
      setToast({
        id: Date.now(),
        text: `Token verified for ${result.display_name}. You can now ask for live queue updates.`,
      });
    } catch (err) {
      setVerifyError(err?.message || "Unable to verify that token right now.");
    } finally {
      setVerifyLoading(false);
    }
  };

  const handleSignOut = () => {
    setSession(null);
    try {
      localStorage.removeItem(SESSION_KEY);
    } catch {
      // ignore
    }
    setToast({ id: Date.now(), text: "Token verification cleared from this device." });
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const latestAssistantId = [...messages]
    .reverse()
    .find((m) => m.role === "assistant" && !m.error)?.message_id;

  return (
    <div className="flex h-screen w-full overflow-hidden bg-soft-ivory text-dark-text">
      <ChatSidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        conversations={conversations}
        activeConversationId={conversationId}
        onSelectConversation={handleSelectConversation}
        onNewChat={handleNewChat}
        onDeleteConversation={handleDeleteConversation}
        onClearCurrent={handleClearCurrent}
        session={session}
        onOpenVerify={() => {
          setVerifyError("");
          setVerifyOpen(true);
          setSidebarOpen(false);
        }}
        onSignOut={handleSignOut}
        notificationsEnabled={notificationsEnabled}
        onToggleNotifications={handleToggleNotifications}
        dbStatus={health.database}
      />

      {/* Main Chat Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-ivory-border bg-white/90 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open conversation history"
              className="inline-flex h-11 w-11 items-center justify-center rounded-xl text-deep-teal hover:bg-soft-ivory lg:hidden"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <div className="min-w-0">
              <p className="text-[16px] font-bold text-deep-teal truncate leading-tight">
                Queue Cure AI Assistant
              </p>
              <p className="text-[13px] text-muted-teal truncate leading-tight">
                Your Wait, Made Smarter.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Live Updates Status Badge (icon + text for accessibility) */}
            <span
              className={`hidden sm:inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[13px] font-semibold ${
                socketConnected
                  ? "border-deep-teal/15 bg-mint-soft text-deep-teal"
                  : "border-amber bg-amber-soft text-deep-teal"
              }`}
              title="Real-time Socket.IO connection status"
            >
              {socketConnected ? (
                <>
                  <Wifi className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Live Updates Connected</span>
                </>
              ) : (
                <>
                  <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Live Updates Reconnecting</span>
                </>
              )}
            </span>

            {!session ? (
              <button
                type="button"
                onClick={() => {
                  setVerifyError("");
                  setVerifyOpen(true);
                }}
                className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl bg-mint px-3.5 text-[14px] font-bold text-deep-teal hover:bg-mint-soft transition-colors"
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                <span className="sm:hidden">Verify</span>
                <span className="hidden sm:inline">Verify Token</span>
              </button>
            ) : (
              <span className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-mint-soft border border-mint px-3 text-[13px] font-semibold text-deep-teal">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                <span>{session.verified_token_ids?.[0] || "Verified"}</span>
              </span>
            )}
          </div>
        </header>

        {/* Live In-App Toast Banner */}
        <AnimatePresence>
          {toast && (
            <motion.div
              initial={{ opacity: 0, y: -12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              role="status"
              aria-live="polite"
              className="mx-4 mt-3 flex items-center justify-between gap-3 rounded-2xl border border-deep-teal/20 bg-mint px-4 py-3 text-deep-teal shadow-soft-card sm:mx-6"
            >
              <div className="flex items-center gap-2.5 text-[15px] font-medium">
                <Bell className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{toast.text}</span>
              </div>
              <button
                type="button"
                onClick={() => setToast(null)}
                aria-label="Dismiss notification"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg hover:bg-deep-teal/10"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Offline / Degraded Service Notice */}
        {health.status === "offline" && (
          <div className="mx-4 mt-3 rounded-2xl border border-amber bg-amber-soft px-4 py-2.5 text-[14px] text-deep-teal sm:mx-6" role="alert">
            <strong>Backend offline:</strong> Unable to connect to the Queue Cure AI server. Please make sure the backend is running on port 8000.
          </div>
        )}

        {/* Conversation Area */}
        <main
          className="flex-1 overflow-y-auto px-4 py-5 sm:px-6 qc-scroll"
          aria-live="polite"
          aria-label="Chat messages"
        >
          {messages.length === 0 ? (
            <WelcomeScreen onSelectPrompt={(prompt) => handleSend(prompt)} disabled={isSending} />
          ) : (
            <div className="mx-auto flex w-full max-w-3xl flex-col gap-5 pb-4">
              {messages.map((msg) => (
                <MessageBubble
                  key={msg.message_id}
                  message={msg}
                  isLatestAssistant={msg.message_id === latestAssistantId}
                  onRegenerate={handleRegenerate}
                  onRetry={handleRetry}
                  onQuickReply={(q) => handleSend(q)}
                  onSelectToken={handleSelectToken}
                  onOpenVerify={() => {
                    setVerifyError("");
                    setVerifyOpen(true);
                  }}
                  disabled={isSending}
                />
              ))}

              {isSending && (
                <div className="flex items-center gap-3" role="status" aria-label="Assistant is typing">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-mint text-deep-teal text-[13px] font-bold">
                    QC
                  </div>
                  <div className="inline-flex items-center gap-1.5 rounded-3xl rounded-tl-md border border-ivory-border bg-white px-5 py-4 shadow-soft-card">
                    <span className="qc-dot h-2.5 w-2.5 rounded-full bg-deep-teal" />
                    <span className="qc-dot h-2.5 w-2.5 rounded-full bg-deep-teal" />
                    <span className="qc-dot h-2.5 w-2.5 rounded-full bg-deep-teal" />
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </main>

        {/* Fixed Message Composer */}
        <footer className="shrink-0 border-t border-ivory-border bg-soft-ivory/95 px-4 pt-3 pb-4 sm:px-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="mx-auto flex w-full max-w-3xl items-end gap-2.5 rounded-3xl border border-ivory-border bg-white p-2 shadow-composer focus-within:border-deep-teal"
          >
            <label htmlFor="qc-composer" className="sr-only">
              Ask Queue Cure AI about your token, waiting time, or clinic visit
            </label>
            <textarea
              ref={composerRef}
              id="qc-composer"
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about your token, waiting time, or clinic visit..."
              disabled={isSending}
              className="max-h-32 min-h-[48px] flex-1 resize-none bg-transparent px-3.5 py-2.5 text-[16px] text-dark-text placeholder:text-muted-teal/75 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!input.trim() || isSending}
              aria-label="Send message"
              className="inline-flex h-12 min-w-[56px] shrink-0 items-center justify-center gap-1.5 rounded-2xl bg-warm-coral px-4 text-[15px] font-bold text-deep-teal hover:bg-warm-coral-hover disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
            >
              <Send className="h-5 w-5" aria-hidden="true" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
          <p className="mx-auto mt-2 max-w-3xl text-center text-[12px] text-muted-teal">
            Queue Cure AI provides queue and clinic guidance only — not medical advice. For emergencies, call emergency services or alert clinic staff.
          </p>
        </footer>
      </div>

      <VerifyTokenModal
        isOpen={verifyOpen}
        onClose={() => setVerifyOpen(false)}
        onVerify={handleVerifyToken}
        isLoading={verifyLoading}
        error={verifyError}
      />
    </div>
  );
}
