// Large tiles that lead somewhere: an icon, a title, one line that says what waits there. "compact" (only "+ Enter",
// ADR-0166): on a phone a row of a list (icon, title, status, chevron; no line of text), above 48rem a tile with its
// line of text on one line; the status ("today ✓ 07:40") at the right. The link's name always holds all of it.
import { Icon } from "./Icon";

export interface Tile {
  title: string;
  text: string;
  icon: string;
  href: string;
}

export interface StatusTile extends Tile {
  status?: string; // as shown: "heute ✓ 07:40"
  said?: string; // as read out: "heute 07:40 eingetragen"
}

export function Tiles({ tiles, compact = false }: { tiles: readonly StatusTile[]; compact?: boolean }) {
  return (
    <div className={compact ? "hub-grid hub-grid--compact" : "hub-grid"}>
      {tiles.map((tile) => (
        <a
          key={`${tile.href}-${tile.title}`}
          className="hub-tile"
          href={tile.href}
          title={compact ? tile.text : undefined}
          aria-label={
            compact ? [tile.title, tile.text, tile.said ?? tile.status].filter(Boolean).join(", ") : undefined
          }
        >
          <span className="hub-icon">
            <Icon name={tile.icon} />
          </span>
          <span className="hub-tile-words">
            <strong>{tile.title}</strong>
            <span className="muted small">{tile.text}</span>
          </span>
          {compact && tile.status && <span className="hub-status">{tile.status}</span>}
          {compact && <Icon name="chevron-right" className="hub-chevron" />}
        </a>
      ))}
    </div>
  );
}
