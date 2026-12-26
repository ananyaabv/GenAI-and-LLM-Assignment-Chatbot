import { io } from "socket.io-client";

const SOCKET_URL = (import.meta.env.VITE_SOCKET_URL || "").replace(/\/$/, "");

export const QUEUE_EVENT_NAMES = [
  "queue_updated",
  "token_called",
  "token_completed",
  "token_skipped",
  "token_cancelled",
  "priority_updated",
  "wait_time_updated",
];

/**
 * Create a resilient Socket.IO client configured for automatic reconnection.
 */
export function createQueueSocket(accessToken) {
  const options = {
    transports: ["websocket", "polling"],
    reconnection: true,
    reconnectionAttempts: Infinity,
    reconnectionDelay: 1500,
    reconnectionDelayMax: 8000,
    auth: accessToken ? { access_token: accessToken } : {},
  };
  return SOCKET_URL ? io(SOCKET_URL, options) : io(options);
}
