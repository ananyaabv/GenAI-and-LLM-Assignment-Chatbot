import React from "react";
import { motion } from "framer-motion";
import {
  Clock,
  FileText,
  HelpCircle,
  RotateCcw,
  Ticket,
  Users,
} from "lucide-react";

const SUGGESTED_CARDS = [
  {
    title: "Track My Token",
    prompt: "Where is my token now?",
    description: "Check your current token status and room.",
    Icon: Ticket,
    accent: "bg-mint text-deep-teal",
  },
  {
    title: "Check Waiting Time",
    prompt: "How long will I have to wait?",
    description: "Get the latest estimated waiting time.",
    Icon: Clock,
    accent: "bg-amber-soft text-deep-teal",
  },
  {
    title: "Patients Ahead of Me",
    prompt: "How many people are ahead of me?",
    description: "See your live position in the queue.",
    Icon: Users,
    accent: "bg-mint-soft text-deep-teal",
  },
  {
    title: "Clinic Timings",
    prompt: "Is the clinic still open and what are the clinic timings?",
    description: "View opening and closing hours.",
    Icon: HelpCircle,
    accent: "bg-soft-ivory text-deep-teal",
  },
  {
    title: "Registration Help",
    prompt: "What documents should I bring and how do I register?",
    description: "Step-by-step check-in guidance.",
    Icon: FileText,
    accent: "bg-mint-soft text-deep-teal",
  },
  {
    title: "Missed Token Assistance",
    prompt: "What happens if I miss my turn?",
    description: "Learn how skipped tokens are recalled.",
    Icon: RotateCcw,
    accent: "bg-amber-soft text-deep-teal",
  },
];

export default function WelcomeScreen({ onSelectPrompt, disabled }) {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col items-center justify-center px-4 py-8 sm:py-12">
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
        className="text-center max-w-2xl"
      >
        <div className="mx-auto mb-4 inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-deep-teal text-mint shadow-soft-card">
          <Ticket className="h-7 w-7" aria-hidden="true" />
        </div>

        <h1 className="font-display text-3xl sm:text-4xl font-semibold text-deep-teal tracking-tight">
          Welcome to Queue Cure AI
        </h1>

        <p className="mt-3 text-[17px] leading-relaxed text-muted-teal">
          Waiting at a clinic shouldn&apos;t be confusing. Ask me about your token, waiting time or clinic visit. I&apos;m here to help.
        </p>
      </motion.div>

      <div
        className="mt-8 grid w-full grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-3"
        role="group"
        aria-label="Suggested questions"
      >
        {SUGGESTED_CARDS.map((card, index) => {
          const Icon = card.Icon;
          return (
            <motion.button
              key={card.title}
              type="button"
              disabled={disabled}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: index * 0.04 }}
              onClick={() => onSelectPrompt(card.prompt)}
              className="group flex min-h-[116px] flex-col items-start rounded-2xl border border-ivory-border bg-white p-4 text-left shadow-soft-card transition-all hover:border-deep-teal/40 hover:-translate-y-0.5 disabled:opacity-60 disabled:cursor-not-allowed"
            >
              <span
                className={`mb-3 inline-flex h-10 w-10 items-center justify-center rounded-xl ${card.accent}`}
              >
                <Icon className="h-5 w-5" aria-hidden="true" />
              </span>
              <span className="text-[16px] font-bold text-deep-teal group-hover:underline">
                {card.title}
              </span>
              <span className="mt-1 text-[14px] text-muted-teal leading-snug">
                {card.description}
              </span>
            </motion.button>
          );
        })}
      </div>
    </div>
  );
}
