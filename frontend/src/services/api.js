/**
 * Centralized API client for Queue Cure AI backend.
 * Reads base URL from VITE_API_BASE_URL (or falls back to same-origin proxy).
 */

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function buildUrl(path) {
  return API_BASE ? `${API_BASE}${path}` : path;
}

function buildHeaders(accessToken) {
  const headers = {
    "Content-Type": "application/json",
  };
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }
  return headers;
}

async function parseResponse(response) {
  let payload = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    payload = await response.json();
  } else {
    const text = await response.text();
    payload = text ? { detail: text } : null;
  }

  if (!response.ok) {
    const err = new Error(
      payload?.detail ||
        "We're having trouble reaching Queue Cure AI right now. Please try again shortly."
    );
    err.status = response.status;
    err.payload = payload;
    throw err;
  }
  return payload;
}

async function safeFetch(url, options) {
  try {
    return await fetch(url, options);
  } catch {
    const err = new Error(
      "I'm unable to connect to the Queue Cure AI server right now. Please check your connection and try again shortly."
    );
    err.status = 0;
    throw err;
  }
}

export async function sendChatMessage({
  message,
  conversationId,
  tokenId,
  verificationCode,
  accessToken,
}) {
  const body = {
    message,
    conversation_id: conversationId || null,
    token_id: tokenId || null,
    verification_code: verificationCode || null,
  };
  const response = await safeFetch(buildUrl("/api/chat"), {
    method: "POST",
    headers: buildHeaders(accessToken),
    body: JSON.stringify(body),
  });
  return parseResponse(response);
}

export async function verifyPatientToken({ tokenId, verificationCode }) {
  const response = await safeFetch(buildUrl("/api/chat/verify-token"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      token_id: tokenId,
      verification_code: verificationCode,
    }),
  });
  return parseResponse(response);
}

export async function fetchConversations(accessToken) {
  const response = await safeFetch(buildUrl("/api/chat/conversations"), {
    headers: buildHeaders(accessToken),
  });
  return parseResponse(response);
}

export async function fetchConversationHistory(conversationId, accessToken) {
  const response = await safeFetch(
    buildUrl(`/api/chat/history/${encodeURIComponent(conversationId)}`),
    {
      headers: buildHeaders(accessToken),
    }
  );
  return parseResponse(response);
}

export async function deleteConversation(conversationId, accessToken) {
  const response = await safeFetch(
    buildUrl(`/api/chat/history/${encodeURIComponent(conversationId)}`),
    {
      method: "DELETE",
      headers: buildHeaders(accessToken),
    }
  );
  return parseResponse(response);
}

export async function fetchTokenStatus(tokenId, accessToken, verificationCode) {
  const qs = verificationCode
    ? `?verification_code=${encodeURIComponent(verificationCode)}`
    : "";
  const response = await safeFetch(
    buildUrl(`/api/chat/token-status/${encodeURIComponent(tokenId)}${qs}`),
    {
      headers: buildHeaders(accessToken),
    }
  );
  return parseResponse(response);
}

export async function fetchClinicInfo(clinicId = "clinic-main") {
  const response = await safeFetch(
    buildUrl(`/api/chat/clinic-info/${encodeURIComponent(clinicId)}`)
  );
  return parseResponse(response);
}

export async function fetchHealth() {
  const response = await safeFetch(buildUrl("/api/chat/health"));
  return parseResponse(response);
}
