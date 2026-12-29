// What the server said after a change (core/said.py): "Saved.", a problem with the input, a calm pointer. A text
// marked ``html`` was built by the server as safe HTML (telephone links, the way to the crisis plan); everything
// else is plain text.
import type { components } from "../api/schema";

export type Outcome = components["schemas"]["Outcome"];

export function Said({ outcome }: { outcome: Outcome | undefined }) {
  if (!outcome || outcome.said.length === 0) return null;
  return (
    <ul className="messages" aria-live="polite">
      {outcome.said.map((said) => {
        const role = said.level === "error" ? "alert" : undefined;
        const className = `message message-${said.level}`;
        return said.html ? (
          <li
            key={said.text}
            className={className}
            role={role}
            // biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own text, marked safe there (core/said.py)
            dangerouslySetInnerHTML={{ __html: said.text }}
          />
        ) : (
          <li key={said.text} className={className} role={role}>
            {said.text}
          </li>
        );
      })}
    </ul>
  );
}
