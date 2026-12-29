// "Customize the page" (ADR-0024): the panel with the view, adding a widget and the hints; the tools in a
// widget's bar (arrows and sizes for keyboards and wherever dragging is hard, remove); the catalogue of widgets.

import { type ReactNode, useEffect, useRef, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { Icon } from "../../ui/Icon";
import type { KindOfWidget } from "./api";
import { STEPS, type Step } from "./layout";
import { messages } from "./messages";
import { phoneMessages } from "./phoneMessages";
import "./phone.css";

const t = translator(messages);
const tp = translator(phoneMessages);
const SIGNS: Record<Step, string> = {
  up: "↑",
  down: "↓",
  left: "←",
  right: "→",
  wider: "⇔",
  narrower: "⇿",
  taller: "⇕",
  shorter: "⇳",
};

interface ToolsProps {
  onStep: (how: Step) => void;
  onSettings: () => void;
  onRemove: () => void;
}

/** On a phone, while customizing (request, 2026-12-21: "die Widgets auf dem Handy sollen im Anpassungsmodus eine Option
 * bieten dieses zu entfernen", "ich kann die Widgets nicht konfigurieren auf dem Handy"): settings (⚙) and removing,
 * which asks once, a finger slips easily. */
export function PhoneTools({
  name,
  onSettings,
  onRemove,
}: {
  name: string;
  onSettings: () => void;
  onRemove: () => void;
}) {
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <span className="widget-phone-tools">
        <button
          type="button"
          className="icon-button"
          aria-label={tp("settingsNamed", { name })}
          title={tp("settingsNamed", { name })}
          onClick={onSettings}
        >
          <Icon name="settings" />
        </button>
        <button
          type="button"
          className="icon-button"
          aria-label={tp("removeNamed", { name })}
          title={tp("removeNamed", { name })}
          onClick={() => setAsking(true)}
        >
          <Icon name="x" />
        </button>
      </span>
    );
  }
  return (
    <fieldset className="widget-remove-ask">
      <legend className="small">{tp("removeAsk", { name })}</legend>
      <button type="button" className="button-small button-danger" onClick={onRemove}>
        {tp("removeYes")}
      </button>
      <button type="button" className="button-small button-secondary" onClick={() => setAsking(false)}>
        {tp("keep")}
      </button>
    </fieldset>
  );
}

export function Tools({ onStep, onSettings, onRemove }: ToolsProps) {
  return (
    <span className="widget-tools">
      <span className="widget-arrange">
        {STEPS.map((how) => (
          <button
            key={how}
            type="button"
            className="icon-button"
            aria-label={t(how)}
            title={t(how)}
            onClick={() => onStep(how)}
          >
            {SIGNS[how]}
          </button>
        ))}
      </span>
      <button
        type="button"
        className="icon-button"
        aria-label={t("settings")}
        title={t("settings")}
        onClick={onSettings}
      >
        <Icon name="settings" />
      </button>
      <button type="button" className="icon-button" aria-label={t("remove")} title={t("remove")} onClick={onRemove}>
        <Icon name="x" />
      </button>
    </span>
  );
}

interface PanelProps {
  fixed: boolean;
  narrow: boolean;
  viewMode: string; // where the form posts to
  back: string; // where the server leads back to after the change of view
  status: string;
  onAdd: () => void;
  onCompact?: () => void; // every widget up as far as there is room
  children?: ReactNode; // the order on a phone
}

export function EditPanel({ fixed, narrow, viewMode, back, status, onAdd, onCompact, children }: PanelProps) {
  return (
    <div className="home-customize" id="home-customize">
      {/* the view is the account's setting, changed by the server as before: an ordinary form */}
      <form method="post" action={viewMode} className="view-switch home-view-switch" aria-label={t("howMuchDetail")}>
        <input type="hidden" name="csrfmiddlewaretoken" value={boot().csrf} />
        <input type="hidden" name="next" value={back} />
        <span>{t("view")}</span>
        <button type="submit" name="mode" value="simple" aria-pressed={fixed}>
          {t("simple")}
        </button>
        <button type="submit" name="mode" value="full" aria-pressed={!fixed}>
          {t("detailed")}
        </button>
      </form>
      {fixed ? (
        <p className="home-edit-hint">{t("fixedHint")}</p>
      ) : (
        <>
          <button type="button" className="button-secondary button-small" data-add-widget onClick={onAdd}>
            + {t("addWidget")}
          </button>
          {!narrow && onCompact && (
            <button
              type="button"
              className="button-secondary button-small"
              title={t("closeGapsHint")}
              onClick={onCompact}
            >
              {t("closeGaps")}
            </button>
          )}
          <p className="home-edit-hint">{t(narrow ? "narrowHint" : "editHint")}</p>
          {children}
          <p className="visually-hidden" aria-live="polite">
            {status}
          </p>
        </>
      )}
    </div>
  );
}

interface CatalogProps {
  open: boolean;
  kinds: KindOfWidget[];
  present: ReadonlySet<string>;
  busy: boolean;
  onChoose: (kind: KindOfWidget) => void;
  onClose: () => void;
}

export function Catalog({ open, kinds, present, busy, onChoose, onClose }: CatalogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (open && !element.open) element.showModal?.();
    if (!open && element.open) element.close?.();
  }, [open]);
  return (
    <dialog className="editor" ref={dialog} aria-labelledby="catalog-title" onClose={onClose}>
      <h2 id="catalog-title">{t("addWidget")}</h2>
      <p className="muted">{t("chooseOne")}</p>
      <ul className="catalog">
        {kinds.map((kind) => (
          <li key={kind.key}>
            <button type="button" className="catalog-item" disabled={busy} onClick={() => onChoose(kind)}>
              <strong>{kind.name}</strong>
              <span>{kind.description}</span>
              {present.has(kind.key) && <span className="catalog-present">✓ {t("alreadyThere")}</span>}
            </button>
          </li>
        ))}
      </ul>
      <div className="editor-buttons">
        <span className="spacer" />
        <button type="button" className="button-secondary" onClick={onClose}>
          {t("close")}
        </button>
      </div>
    </dialog>
  );
}
