// Every entry of the phase, newest first, each to change or delete (request, 2026-12-13: "Unten in dem Verlauf will ich
// die Möglichkeit haben, Einträge zu ändern oder zu löschen"). Symptoms are changed in the form above (?e=<id>), a
// temperature in its own form; one from a device is only shown.
import { useState } from "react";
import { translator } from "../../app/i18n";
import type { IllnessRecord } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function Records({
  records,
  busy,
  onChange,
  onDelete,
}: {
  records: readonly IllnessRecord[];
  busy: boolean;
  onChange: (record: IllnessRecord) => void;
  onDelete: (record: IllnessRecord) => void;
}) {
  const [asking, setAsking] = useState("");
  return (
    <ul className="ill-records">
      {records.map((record) => {
        const key = `${record.kind}-${record.id || record.label + record.at}`;
        return (
          <li key={key}>
            <span className="ill-record-when">
              {record.label} · {record.at || t("noTime")}
            </span>{" "}
            <span>
              {record.text}
              {record.fever && <span className="badge badge--warn"> {t("fever")}</span>}
            </span>
            {record.id ? (
              asking === key ? (
                <span role="alert">
                  {" "}
                  {t("reallyDelete")}{" "}
                  <button
                    type="button"
                    className="danger button-small"
                    disabled={busy}
                    onClick={() => {
                      setAsking("");
                      onDelete(record);
                    }}
                  >
                    {t("yesDelete")}
                  </button>{" "}
                  <button type="button" className="button-secondary button-small" onClick={() => setAsking("")}>
                    {t("cancel")}
                  </button>
                </span>
              ) : (
                <span className="ill-record-actions">
                  <button type="button" className="link-button" disabled={busy} onClick={() => onChange(record)}>
                    {t("change")}
                  </button>
                  <button type="button" className="link-button" disabled={busy} onClick={() => setAsking(key)}>
                    {t("delete")}
                  </button>
                </span>
              )
            ) : (
              <span className="muted small"> · {t("fromDevice")}</span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
