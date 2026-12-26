import React from "react";
import {
  AlertTriangle,
  BellRing,
  CheckCircle2,
  Clock,
  Info,
  MapPin,
  SkipForward,
  Ticket,
  Users,
  XCircle,
} from "lucide-react";

const STATUS_META = {
  waiting: {
    label: "Waiting in Queue",
    bg: "bg-amber-soft border-amber",
    text: "text-deep-teal",
    Icon: Clock,
  },
  approaching: {
    label: "Turn Approaching",
    bg: "bg-amber border-deep-teal/20",
    text: "text-deep-teal",
    Icon: BellRing,
  },
  called: {
    label: "Called — Proceed Now",
    bg: "bg-mint border-deep-teal/25",
    text: "text-deep-teal",
    Icon: CheckCircle2,
  },
  recalled: {
    label: "Recalled to Queue",
    bg: "bg-mint-soft border-mint",
    text: "text-deep-teal",
    Icon: CheckCircle2,
  },
  completed: {
    label: "Visit Completed",
    bg: "bg-mint-soft border-mint",
    text: "text-deep-teal",
    Icon: CheckCircle2,
  },
  skipped: {
    label: "Skipped — Check Desk",
    bg: "bg-amber-soft border-amber",
    text: "text-deep-teal",
    Icon: SkipForward,
  },
  cancelled: {
    label: "Token Cancelled",
    bg: "bg-soft-ivory border-ivory-border",
    text: "text-dark-text",
    Icon: XCircle,
  },
};

export default function QueueStatusChip({ queueData }) {
  if (!queueData) return null;

  const meta = STATUS_META[queueData.status] || {
    label: queueData.status || "Status Update",
    bg: "bg-soft-ivory border-ivory-border",
    text: "text-deep-teal",
    Icon: Info,
  };
  const StatusIcon = meta.Icon;

  return (
    <div
      className="mt-3 rounded-2xl border border-ivory-border bg-soft-ivory/80 p-3.5"
      role="status"
      aria-label={`Live queue summary for token ${queueData.token_id}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-ivory-border">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-deep-teal text-white">
            <Ticket className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <p className="text-[16px] font-bold text-deep-teal leading-tight">
              Token {queueData.token_id}
            </p>
            <p className="text-[14px] text-muted-teal leading-tight">
              {queueData.department}
            </p>
          </div>
        </div>

        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[14px] font-semibold ${meta.bg} ${meta.text}`}
        >
          <StatusIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{meta.label}</span>
        </span>
      </div>

      <div className="mt-2.5 grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-[14px]">
        {queueData.current_serving_token && (
          <div className="flex items-center gap-2 rounded-xl bg-white px-3 py-2 border border-ivory-border/80">
            <Info className="h-4 w-4 text-deep-teal shrink-0" aria-hidden="true" />
            <div>
              <span className="block text-[12px] font-medium text-muted-teal">Now Serving</span>
              <span className="font-bold text-deep-teal">{queueData.current_serving_token}</span>
            </div>
          </div>
        )}

        {queueData.patients_ahead !== null && queueData.patients_ahead !== undefined && (
          <div className="flex items-center gap-2 rounded-xl bg-white px-3 py-2 border border-ivory-border/80">
            <Users className="h-4 w-4 text-deep-teal shrink-0" aria-hidden="true" />
            <div>
              <span className="block text-[12px] font-medium text-muted-teal">Ahead of You</span>
              <span className="font-bold text-deep-teal">
                {queueData.patients_ahead}{" "}
                {queueData.patients_ahead === 1 ? "patient" : "patients"}
              </span>
            </div>
          </div>
        )}

        <div className="flex items-center gap-2 rounded-xl bg-white px-3 py-2 border border-ivory-border/80">
          <MapPin className="h-4 w-4 text-deep-teal shrink-0" aria-hidden="true" />
          <div>
            <span className="block text-[12px] font-medium text-muted-teal">Room</span>
            <span className="font-bold text-deep-teal">{queueData.room}</span>
          </div>
        </div>
      </div>

      {queueData.estimated_wait_range && (
        <p className="mt-2.5 flex items-center gap-1.5 text-[14px] font-medium text-deep-teal">
          <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Estimated wait: {queueData.estimated_wait_range}</span>
        </p>
      )}

      {queueData.is_delayed && (
        <div className="mt-2.5 flex items-start gap-2 rounded-xl border border-amber bg-amber-soft px-3 py-2 text-[14px] text-deep-teal">
          <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" aria-hidden="true" />
          <span>
            <strong>Queue delay:</strong>{" "}
            {queueData.delay_reason || "Staff have reported a temporary delay."}
          </span>
        </div>
      )}
    </div>
  );
}
