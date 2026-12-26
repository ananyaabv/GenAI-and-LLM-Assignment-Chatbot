import React from "react";
import {
  Bell,
  BellOff,
  LogOut,
  MessageSquare,
  Plus,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";

export default function ChatSidebar({
  isOpen,
  onClose,
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onDeleteConversation,
  onClearCurrent,
  session,
  onOpenVerify,
  onSignOut,
  notificationsEnabled,
  onToggleNotifications,
  dbStatus,
}) {
  return (
    <>
      {isOpen && (
        <div
          className="fixed inset-0 z-30 bg-deep-teal/35 backdrop-blur-[2px] lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Conversation history and preferences"
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col bg-deep-teal text-white transition-transform duration-200 lg:static lg:translate-x-0 ${
          isOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand Header */}
        <div className="flex items-center justify-between px-5 pt-5 pb-4 border-b border-white/10">
          <div>
            <div className="flex items-center gap-2">
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-mint text-deep-teal font-bold text-sm">
                QC
              </span>
              <span className="font-display text-xl font-semibold tracking-tight text-white">
                Queue Cure AI
              </span>
            </div>
            <p className="mt-1 text-[13px] text-mint/90">Your Wait, Made Smarter.</p>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close sidebar"
            className="inline-flex h-10 w-10 items-center justify-center rounded-xl text-white/80 hover:bg-white/10 lg:hidden"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {/* Primary Action */}
        <div className="px-4 pt-4 pb-2 space-y-2">
          <button
            type="button"
            onClick={onNewChat}
            className="flex w-full min-h-[46px] items-center justify-center gap-2 rounded-2xl bg-warm-coral px-4 text-[15px] font-bold text-deep-teal hover:bg-warm-coral-hover transition-colors"
          >
            <Plus className="h-5 w-5" aria-hidden="true" />
            <span>New Chat</span>
          </button>

          <button
            type="button"
            onClick={onClearCurrent}
            className="flex w-full min-h-[42px] items-center justify-center gap-2 rounded-xl border border-white/20 bg-white/5 px-3 text-[14px] font-medium text-white/90 hover:bg-white/10 transition-colors"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            <span>Clear Conversation</span>
          </button>
        </div>

        {/* Conversation History */}
        <div className="flex-1 overflow-y-auto px-3 py-3 qc-scroll">
          <h2 className="px-2 mb-2 text-[12px] font-semibold uppercase tracking-wider text-mint/75">
            Recent Conversations
          </h2>

          {conversations.length === 0 ? (
            <p className="px-2 py-3 text-[14px] text-white/65 leading-relaxed">
              {dbStatus === "connected"
                ? "Your saved clinic conversations will appear here."
                : "Conversation history requires the backend database connection."}
            </p>
          ) : (
            <ul className="space-y-1">
              {conversations.map((conv) => {
                const isActive = conv.conversation_id === activeConversationId;
                return (
                  <li key={conv.conversation_id} className="group flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => onSelectConversation(conv.conversation_id)}
                      className={`flex flex-1 min-h-[44px] items-center gap-2.5 rounded-xl px-3 py-2 text-left text-[14px] transition-colors ${
                        isActive
                          ? "bg-white/15 font-semibold text-white"
                          : "text-white/80 hover:bg-white/10"
                      }`}
                    >
                      <MessageSquare className="h-4 w-4 shrink-0 text-mint" aria-hidden="true" />
                      <span className="truncate">{conv.title || "Clinic Chat"}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteConversation(conv.conversation_id)}
                      aria-label={`Delete conversation ${conv.title || ""}`}
                      className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-white/55 hover:bg-white/10 hover:text-warm-coral transition-colors"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {/* Footer: Verification & Notification Toggle */}
        <div className="border-t border-white/10 p-4 space-y-2.5">
          <button
            type="button"
            onClick={onToggleNotifications}
            aria-pressed={notificationsEnabled}
            className="flex w-full min-h-[44px] items-center justify-between rounded-xl bg-white/10 px-3.5 text-[14px] font-medium text-white hover:bg-white/15 transition-colors"
          >
            <span className="flex items-center gap-2">
              {notificationsEnabled ? (
                <Bell className="h-4 w-4 text-mint" aria-hidden="true" />
              ) : (
                <BellOff className="h-4 w-4 text-white/70" aria-hidden="true" />
              )}
              <span>In-App Alerts</span>
            </span>
            <span
              className={`rounded-full px-2 py-0.5 text-[12px] font-bold ${
                notificationsEnabled ? "bg-mint text-deep-teal" : "bg-white/15 text-white/80"
              }`}
            >
              {notificationsEnabled ? "ON" : "OFF"}
            </span>
          </button>

          {session ? (
            <div className="rounded-2xl bg-white/10 p-3">
              <div className="flex items-center gap-2 text-mint">
                <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="text-[13px] font-semibold truncate">
                  Verified: {session.display_name}
                </span>
              </div>
              {session.verified_token_ids?.length > 0 && (
                <p className="mt-1 text-[12px] text-white/80">
                  Tokens: {session.verified_token_ids.join(", ")}
                </p>
              )}
              <button
                type="button"
                onClick={onSignOut}
                className="mt-2.5 flex w-full min-h-[38px] items-center justify-center gap-1.5 rounded-xl border border-white/20 text-[13px] font-medium text-white/90 hover:bg-white/10 transition-colors"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Clear Verification</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={onOpenVerify}
              className="flex w-full min-h-[44px] items-center justify-center gap-2 rounded-xl bg-mint px-3.5 text-[14px] font-bold text-deep-teal hover:bg-mint-soft transition-colors"
            >
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              <span>Verify My Token</span>
            </button>
          )}
        </div>
      </aside>
    </>
  );
}
