import React, { useEffect, useRef, useState } from "react";
import { ShieldCheck, X, Loader2, AlertCircle } from "lucide-react";

export default function VerifyTokenModal({ isOpen, onClose, onVerify, isLoading, error }) {
  const [tokenId, setTokenId] = useState("");
  const [code, setCode] = useState("");
  const [localError, setLocalError] = useState("");
  const inputRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      setLocalError("");
      setTimeout(() => inputRef.current?.focus(), 60);
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const handleEsc = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanedToken = tokenId.trim().toUpperCase();
    const cleanedCode = code.trim();
    if (!cleanedToken) {
      setLocalError("Please enter your token number (for example, GM-018).");
      return;
    }
    if (cleanedCode.length < 4) {
      setLocalError("Please enter the last 4 digits of your registered phone number.");
      return;
    }
    setLocalError("");
    await onVerify({ tokenId: cleanedToken, verificationCode: cleanedCode });
  };

  const displayError = localError || error;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-deep-teal/45 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="verify-token-title"
    >
      <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl border border-ivory-border">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-mint text-deep-teal">
              <ShieldCheck className="h-6 w-6" aria-hidden="true" />
            </div>
            <div>
              <h2 id="verify-token-title" className="text-xl font-bold text-deep-teal">
                Verify Your Token
              </h2>
              <p className="text-[14px] text-muted-teal">
                Keeps your private queue status protected.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close token verification dialog"
            className="inline-flex h-11 w-11 items-center justify-center rounded-xl text-muted-teal hover:bg-soft-ivory hover:text-deep-teal transition-colors"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label
              htmlFor="qc-token-input"
              className="block text-[15px] font-semibold text-deep-teal mb-1.5"
            >
              Token Number
            </label>
            <input
              ref={inputRef}
              id="qc-token-input"
              type="text"
              value={tokenId}
              onChange={(e) => setTokenId(e.target.value.toUpperCase())}
              placeholder="e.g. GM-018"
              autoComplete="off"
              className="w-full min-h-[48px] rounded-2xl border border-ivory-border bg-soft-ivory/60 px-4 text-[16px] text-dark-text placeholder:text-muted-teal/70 focus:border-deep-teal focus:bg-white transition-colors"
            />
          </div>

          <div>
            <label
              htmlFor="qc-code-input"
              className="block text-[15px] font-semibold text-deep-teal mb-1.5"
            >
              Last 4 Digits of Registered Phone
            </label>
            <input
              id="qc-code-input"
              type="password"
              inputMode="numeric"
              maxLength={8}
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="e.g. 4821"
              autoComplete="off"
              className="w-full min-h-[48px] rounded-2xl border border-ivory-border bg-soft-ivory/60 px-4 text-[16px] text-dark-text placeholder:text-muted-teal/70 focus:border-deep-teal focus:bg-white transition-colors"
            />
          </div>

          {displayError && (
            <div
              className="flex items-start gap-2 rounded-2xl border border-amber bg-amber-soft px-3.5 py-2.5 text-[14px] text-deep-teal"
              role="alert"
            >
              <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" aria-hidden="true" />
              <span>{displayError}</span>
            </div>
          )}

          <p className="text-[13px] text-muted-teal leading-relaxed">
            For patient privacy, Queue Cure AI only shows queue positions after verifying your token.
          </p>

          <div className="flex items-center justify-end gap-2.5 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="min-h-[46px] rounded-2xl border border-ivory-border bg-white px-5 text-[15px] font-semibold text-deep-teal hover:bg-soft-ivory transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isLoading}
              className="inline-flex min-h-[46px] items-center justify-center gap-2 rounded-2xl bg-warm-coral px-5 text-[15px] font-bold text-deep-teal hover:bg-warm-coral-hover disabled:opacity-60 transition-colors"
            >
              {isLoading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  <span>Verifying...</span>
                </>
              ) : (
                <span>Verify &amp; Track</span>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
