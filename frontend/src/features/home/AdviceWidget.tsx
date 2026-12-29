// The assistant's recommendations (ADR-0172): the newest morning analysis for today, this week and in general.
// The server makes it after the person got up (assistant/morning.py); "Analyse now" starts one by hand, and while it
// runs the start page asks again every few seconds.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
import { api, unwrap } from "../../api/client";
import { dayAndClock } from "../../app/format";
import { translator } from "../../app/i18n";
import { Modal } from "../../ui/Modal";
import { Said } from "../../ui/Said";
import { type BodyOf, START_KEY } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const ASK_EVERY = 5000; // ms while an analysis runs

export function AdviceWidget({ body }: { body: BodyOf<"advice"> }) {
  const client = useQueryClient();
  const start = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/home/advice")),
    onSuccess: () => void client.invalidateQueries({ queryKey: START_KEY }),
  });
  useEffect(() => {
    if (!body.running) return;
    const timer = window.setInterval(() => void client.invalidateQueries({ queryKey: START_KEY }), ASK_EVERY);
    return () => window.clearInterval(timer);
  }, [body.running, client]);

  if (!body.ready) return <Hint text={t("adviceNoKey")} href={body.settings} />;
  if (!body.on && body.items.length === 0) return <Hint text={t("adviceOff")} href={body.settings} />;
  if (body.on && !body.asked) return <Hint text={t("adviceNotAsked")} href={body.settings} />;
  return (
    <>
      {body.items.length > 0 ? (
        <ol className="advice-list">
          {body.items.map((item) => (
            <li
              key={`${item.title}-${item.text}`}
              className={
                item.removed.length > 0 && item.cancel.length === 0 ? "advice-item advice-item--done" : "advice-item"
              }
            >
              {item.title && <strong className="advice-title">{item.title}</strong>}
              {item.text && <span className="advice-why">{item.text}</span>}
              {item.removed.length > 0 && <Removed entries={item.removed} />}
              {item.cancel.length > 0 && <RemoveFromCalendar entries={item.cancel} />}
            </li>
          ))}
        </ol>
      ) : (
        !body.running && <p className="note">{t("adviceFirst")}</p>
      )}
      {body.running && (
        <p className="note" role="status">
          {t("adviceRunning")}
        </p>
      )}
      <p className="w-foot muted small">
        {body.at && <>{t("adviceMade", { when: dayAndClock(body.at) })} · </>}
        {!body.running && (
          <button type="button" className="link-button" disabled={start.isPending} onClick={() => start.mutate()}>
            {t("adviceNow")}
          </button>
        )}
        {start.data?.started === false && <span className="note"> {t("adviceNotStarted")}</span>}
      </p>
    </>
  );
}

export type Appointment = BodyOf<"advice">["items"][number]["cancel"][number];

// The appointments a recommendation would leave out (ADR-0182): one button, and a short question before anything is
// deleted in the person's calendar (request, 2026-12-14: no password again, but never by accident).
export function RemoveFromCalendar({ entries }: { entries: Appointment[] }) {
  const client = useQueryClient();
  const id = useId();
  const [asking, setAsking] = useState(false);
  const remove = useMutation({
    mutationFn: () =>
      unwrap(api.POST("/api/v1/home/advice/remove", { body: { refs: entries.map((entry) => entry.ref) } })),
    onSuccess: () => {
      setAsking(false);
      void client.invalidateQueries({ queryKey: START_KEY });
    },
  });
  return (
    <span className="advice-act">
      <button type="button" className="button-secondary button-small" onClick={() => setAsking(true)}>
        {t("adviceRemove")}
      </button>
      <Said outcome={remove.data} />
      {asking && (
        <Modal className="editor editor--small" labelledBy={`${id}-title`} onClose={() => setAsking(false)}>
          <h2 id={`${id}-title`}>{t("adviceRemoveAsk")}</h2>
          <ul>
            {entries.map((entry) => (
              <li key={entry.ref}>
                <strong>{entry.title}</strong> <span className="muted">{entry.when}</span>
              </li>
            ))}
          </ul>
          <p className="small muted">{t("adviceRemoveNote")}</p>
          {remove.isError && (
            <p className="note" role="alert">
              {t("saveFailed")}
            </p>
          )}
          <p className="editor-actions">
            <button type="button" className="button-danger" disabled={remove.isPending} onClick={() => remove.mutate()}>
              {t("adviceRemoveYes")}
            </button>{" "}
            <button type="button" className="button-secondary" onClick={() => setAsking(false)}>
              {t("cancel")}
            </button>
          </p>
        </Modal>
      )}
    </span>
  );
}

// Done (request, 2026-12-14: what the button took out of the calendar stays with its recommendation.
export function Removed({ entries }: { entries: Appointment[] }) {
  return (
    <span className="advice-done">
      <span aria-hidden="true">✓ </span>
      {t("adviceRemoved", { names: entries.map((entry) => entry.title).join(", ") })}
    </span>
  );
}

function Hint({ text, href }: { text: string; href: string }) {
  return (
    <>
      <p className="note">{text}</p>
      <p className="w-foot">
        <a href={href}>{t("adviceSettings")}</a>
      </p>
    </>
  );
}
