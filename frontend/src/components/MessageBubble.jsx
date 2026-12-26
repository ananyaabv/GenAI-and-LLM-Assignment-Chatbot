import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  AlertCircle,
  Check,
  Copy,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Ticket,
} from "lucide-react";
import SafeMarkdown from "./SafeMarkdown";
import QueueStatusChip from "./QueueStatusChip";

function formatTimestamp(iso) {
  if (!iso) return "";
  try {
    const date = new Date(iso);
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

export default function MessageBubble({
  message,
  isLatestAssistant,
  onRegenerate,
  onRetry,
  onQuickReply,
  onSelectToken,
  onOpenVerify,
  disabled,
}) {
  const [copied, setCopied] = useState(false);

  const isUser = message.role === "user";
  const isError = Boolean(message.error);
  const isEvent = message.role === "event";

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content || "");
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable in some non-HTTPS contexts
    }
  };

  if (isEvent) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="mx-auto my-2 flex max-w-2xl items-start gap-2.5 rounded-2xl border border-amber bg-amber-soft px-4 py-3 text-deep-teal shadow-sm"
        role="status"
      >
        <Ticket className="h-5 w-5 mt-0.5 shrink-0" aria-hidden="true" />
        <div className="flex-1">
          <p className="text-[14px] font-bold">Live Queue Update</p>
          <p className="text-[15px] leading-snug">{message.content}</p>
        </div>
        <span className="text-[12px] text-muted-teal shrink-0">
          {formatTimestamp(message.timestamp)}
        </span>
      </motion.div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className={`flex w-full ${isUser ? "justify-end" : "justify-start"}`}
    >
      <div
        className={`flex max-w-[90%] sm:max-w-[78%] gap-3 ${
          isUser ? "flex-row-reverse" : "flex-row"
        }`}
      >
        {/* Avatar */}
        <div
          aria-hidden="true"
          className={`mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-[13px] font-bold ${
            isUser
              ? "bg-deep-teal text-white"
              : isError
              ? "bg-amber text-deep-teal"
              : "bg-mint text-deep-teal"
          }`}
        >
          {isUser ? "You" : isError ? <AlertCircle className="h-5 w-5" /> : <Sparkles className="h-5 w-5" />}
        </div>

        {/* Bubble */}
        <div className="flex flex-col">
          <div
            className={`rounded-3xl px-5 py-3.5 shadow-soft-card ${
              isUser
                ? "bg-deep-teal text-white rounded-tr-md"
                : isError
                ? "bg-amber-soft border border-amber text-deep-teal rounded-tl-md"
                : "bg-white border border-ivory-border text-dark-text rounded-tl-md"
            }`}
          >
            {isUser ? (
              <p className="text-[16px] leading-relaxed whitespace-pre-wrap break-words">
                {message.content}
              </p>
            ) : (
              <>
                <SafeMarkdown content={message.content} />
                {message.queue_data && <QueueStatusChip queueData={message.queue_data} />}

                {message.available_tokens?.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {message.available_tokens.map((tok) => (
                      <button
                        key={tok.token_id}
                        type="button"
                        disabled={disabled}
                        onClick={() => onSelectToken(tok.token_id)}
                        className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl border border-deep-teal/25 bg-mint-soft px-3.5 py-2 text-[14px] font-semibold text-deep-teal hover:bg-mint transition-colors"
                      >
                        <Ticket className="h-4 w-4" aria-hidden="true" />
                        <span>
                          {tok.token_id} ({tok.department})
                        </span>
                      </button>
                    ))}
                  </div>
                )}

                {message.data_status === "unauthenticated" && onOpenVerify && (
                  <button
                    type="button"
                    onClick={onOpenVerify}
                    className="mt-3 inline-flex min-h-[42px] items-center gap-2 rounded-xl bg-warm-coral px-4 py-2 text-[14px] font-bold text-deep-teal hover:bg-warm-coral-hover transition-colors"
                  >
                    <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                    <span>Verify Token Now</span>
                  </button>
                )}

                {message.sources?.length > 0 && (
                  <div className="mt-3 flex flex-wrap items-center gap-1.5">
                    {message.sources.map((src) => (
                      <span
                        key={src}
                        className="inline-flex items-center rounded-full bg-soft-ivory border border-ivory-border px-2.5 py-0.5 text-[12px] font-medium text-muted-teal"
                      >
                        Source: {src}
                      </span>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>

          {/* Meta & Action Row */}
          <div
            className={`mt-1.5 flex flex-wrap items-center gap-2 px-1 text-[12px] text-muted-teal ${
              isUser ? "justify-end" : "justify-start"
            }`}
          >
            <span>{formatTimestamp(message.timestamp)}</span>

            {!isUser && !isError && (
              <button
                type="button"
                onClick={handleCopy}
                aria-label="Copy response"
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 hover:bg-white hover:text-deep-teal transition-colors"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Copy</span>
                  </>
                )}
              </button>
            )}

            {!isUser && !isError && isLatestAssistant && onRegenerate && (
              <button
                type="button"
                disabled={disabled}
                onClick={onRegenerate}
                aria-label="Regenerate response"
                className="inline-flex items-center gap-1 rounded-lg px-2 py-1 hover:bg-white hover:text-deep-teal disabled:opacity-50 transition-colors"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Regenerate</span>
              </button>
            )}

            {isError && onRetry && (
              <button
                type="button"
                disabled={disabled}
                onClick={() => onRetry(message)}
                className="inline-flex items-center gap-1 rounded-lg bg-warm-coral px-2.5 py-1 font-bold text-deep-teal hover:bg-warm-coral-hover transition-colors"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Retry</span>
              </button>
            )}
          </div>

          {/* Contextual Quick Reply Suggestions */}
          {!isUser && !isError && isLatestAssistant && message.suggestions?.length > 0 && (
            <div className="mt-2.5 flex flex-wrap gap-2" role="group" aria-label="Follow-up suggestions">
              {message.suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  disabled={disabled}
                  onClick={() => onQuickReply(suggestion)}
                  className="min-h-[38px] rounded-full border border-deep-teal/20 bg-white px-3.5 py-1.5 text-[14px] font-medium text-deep-teal hover:bg-mint-soft hover:border-deep-teal/40 disabled:opacity-50 transition-colors"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
