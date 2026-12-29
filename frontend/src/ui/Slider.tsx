// A slider of the diary (ADR-0041): 0 to 100 in steps of five, with examples for each step. A slider always has
// a position, but a rating the person did not give must not count: it starts "not set" (faint, "nothing chosen
// yet") and only a touched slider has a value; "not given" takes it back.
// While a finger (or the mouse) holds the slider, the value floats above it: the finger covers the thumb and
// everything below it (request, 2026-12-21: "beim Verschieben … überdecke ich den jeweiligen Wert").
import { type CSSProperties, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { translator } from "../app/i18n";
import { messages } from "../app/messages";

const t = translator(messages);

export interface SliderScale {
  key: string;
  text: string;
  low: string;
  high: string;
  examples: Record<string, string>;
}

export function Slider({
  id,
  scale,
  value,
  onChange,
}: {
  id: string;
  scale: SliderScale;
  value: number | null;
  onChange: (value: number | null) => void;
}) {
  const set = value !== null;
  const position = value ?? 50;
  const step = String(Math.round(position / 5) * 5);
  const hasExamples = Object.keys(scale.examples).length > 0;
  const nothing = t("nothingChosen");
  const held = useHeld();
  const track = useRef<HTMLDivElement>(null);
  return (
    <div className={set ? "scale is-set" : "scale"}>
      <label htmlFor={id}>{scale.text}</label>
      <div className="scale-track" ref={track}>
        <input
          type="range"
          id={id}
          min={0}
          max={100}
          step={5}
          value={position}
          className={set ? "scale-input" : "scale-input is-unset"}
          style={{ "--fill": `${position}%` } as CSSProperties}
          aria-valuetext={set ? `${position} / 100` : nothing}
          onChange={(event) => onChange(Number(event.target.value))}
          onPointerDown={() => {
            held.start();
            onChange(position);
          }}
        />
        {held.on &&
          set &&
          track.current &&
          // on the page itself, not in the widget: a widget cuts off what reaches past its edge (request, 2026-12-21
          createPortal(
            <span className="scale-bubble" aria-hidden="true" style={bubbleAt(track.current, position / 100)}>
              <strong>{position}</strong>
              {scale.examples[step] && <span>{scale.examples[step]}</span>}
            </span>,
            document.body,
          )}
      </div>
      <div className="scale-anchors">
        <span>{scale.low}</span>
        <output htmlFor={id}>{set ? position : nothing}</output>
        <span>{scale.high}</span>
      </div>
      {hasExamples && (
        <p className="scale-example" aria-live="polite">
          {set ? (scale.examples[step] ?? "") : t("moveSlider")}
        </p>
      )}
      {set && (
        <button type="button" className="link-button scale-reset" onClick={() => onChange(null)}>
          {t("notGiven")}
        </button>
      )}
    </div>
  );
}

/** Whether a finger or the mouse holds the slider: from pressing it until it is let go anywhere. A cancelled pointer
 * does not count as let go: a browser may hand the drag to the slider itself. */
function useHeld() {
  const [on, setOn] = useState(false);
  useEffect(() => {
    if (!on) return;
    const off = () => setOn(false);
    const events = ["pointerup", "touchend", "touchcancel"] as const;
    for (const name of events) window.addEventListener(name, off);
    return () => {
      for (const name of events) window.removeEventListener(name, off);
    };
  }, [on]);
  return { on, start: () => setOn(true) };
}

const THUMB = 1.4; // rem, as in kindly.css

/** Where the bubble stands on the screen: above the thumb's centre; at the ends it stays within the track. */
function bubbleAt(track: HTMLElement, at: number): CSSProperties {
  const box = track.getBoundingClientRect();
  const rem = Number.parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
  const thumb = THUMB * rem;
  return {
    "--x": `${box.left + thumb / 2 + (box.width - thumb) * at}px`,
    "--y": `${box.top}px`,
    "--at": at,
  } as CSSProperties;
}
