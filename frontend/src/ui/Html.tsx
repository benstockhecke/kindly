// A piece the server wrote with its own templates and escaped there (ADR-0162: findings and statements in the
// server's words). Only for fields the contract names as HTML of a template; never something a person typed into
// the app.
export function Html({
  html,
  as: Tag = "div",
  className,
}: {
  html: string;
  as?: "div" | "p" | "span" | "section";
  className?: string;
}) {
  // biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own templates, escaped there
  return <Tag className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}
