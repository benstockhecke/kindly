// An icon of the site's sprite (static/icons/sprite.svg), decorative: the text beside it says what it means.
import { boot } from "../app/boot";

export function Icon({ name, className }: { name: string; className?: string }) {
  return (
    <svg className={className ? `icon ${className}` : "icon"} aria-hidden="true" focusable="false">
      <use href={`${boot().icons}#i-${name}`} />
    </svg>
  );
}
