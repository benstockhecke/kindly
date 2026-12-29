// The assistant's text as the chat window shows it (static/js/assistant.js: rich): paragraphs, "- " lists and
// **bold**, built as elements, never as HTML (request, 2026-12-13: "Die Formatierung im Chat-Widget passt nicht").
import type { ReactNode } from "react";

function inline(text: string): ReactNode[] {
  return text
    .split(/(\*\*[^*]+\*\*)/)
    .filter(Boolean)
    .map((part, n) =>
      /^\*\*[^*]+\*\*$/.test(part) ? (
        // biome-ignore lint/suspicious/noArrayIndexKey: parts of one line, in their order
        <strong key={n}>{part.slice(2, -2)}</strong>
      ) : (
        part
      ),
    );
}

const BULLET = /^\s*[-•*]\s+/;

export function ChatText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  for (const [b, block] of text.split(/\n{2,}/).entries()) {
    let lines: string[] = [];
    let items: string[] = [];
    const flush = (key: string) => {
      if (lines.length) {
        blocks.push(
          <p key={`${key}p`}>
            {lines.map((line, n) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: the paragraph's lines in their order
              <span key={n}>
                {n > 0 && <br />}
                {inline(line)}
              </span>
            ))}
          </p>,
        );
        lines = [];
      }
      if (items.length) {
        blocks.push(
          <ul key={`${key}u`}>
            {items.map((item, n) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: the list's items in their order
              <li key={n}>{inline(item)}</li>
            ))}
          </ul>,
        );
        items = [];
      }
    };
    for (const [n, line] of block.split("\n").entries()) {
      if (!line.trim()) continue;
      if (BULLET.test(line)) {
        if (lines.length) flush(`${b}-${n}`);
        items.push(line.replace(BULLET, ""));
      } else {
        if (items.length) flush(`${b}-${n}`);
        lines.push(line);
      }
    }
    flush(`${b}-end`);
  }
  return <>{blocks}</>;
}
