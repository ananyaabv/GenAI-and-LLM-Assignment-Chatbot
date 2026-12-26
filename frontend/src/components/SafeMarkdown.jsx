import React from "react";

/**
 * Safely renders light inline markdown (bold text and bullet lists) without dangerouslySetInnerHTML.
 */
function renderInlineBold(text, keyPrefix) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={`${keyPrefix}-b-${idx}`} className="font-semibold text-deep-teal">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={`${keyPrefix}-i-${idx}`} className="italic text-muted-teal">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <React.Fragment key={`${keyPrefix}-t-${idx}`}>{part}</React.Fragment>;
  });
}

export default function SafeMarkdown({ content }) {
  if (!content) return null;

  const lines = String(content).split("\n");
  const blocks = [];
  let currentList = [];

  const flushList = (key) => {
    if (currentList.length > 0) {
      blocks.push(
        <ul key={key} className="my-2 space-y-1.5 pl-5 list-disc marker:text-deep-teal">
          {currentList.map((item, idx) => (
            <li key={`${key}-li-${idx}`} className="text-[16px] leading-relaxed text-dark-text">
              {renderInlineBold(item, `${key}-${idx}`)}
            </li>
          ))}
        </ul>
      );
      currentList = [];
    }
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (/^[-*•]\s+/.test(line)) {
      currentList.push(line.replace(/^[-*•]\s+/, ""));
      return;
    }

    flushList(`ul-${idx}`);

    if (!line) {
      return;
    }

    blocks.push(
      <p key={`p-${idx}`} className="text-[16px] leading-relaxed text-dark-text my-1.5 first:mt-0 last:mb-0">
        {renderInlineBold(line, `p-${idx}`)}
      </p>
    );
  });

  flushList("ul-final");

  return <div className="space-y-1">{blocks}</div>;
}
