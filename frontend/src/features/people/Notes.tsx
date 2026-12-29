// Notes for the next session (ADR-0051): what the person wants to talk about, for one of those they share with.
// No chat: nobody has to answer. What the server says after saving is shown as it comes (ui/Said.tsx).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { numericDay } from "../../app/format";
import { translator } from "../../app/i18n";
import { Icon } from "../../ui/Icon";
import { Said } from "../../ui/Said";
import { deleteNote, leaveNote, PEOPLE_KEY, type People } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function Notes({ people }: { people: People }) {
  const client = useQueryClient();
  const id = useId();
  const [share, setShare] = useState(people.note_targets[0]?.share ?? 0);
  const [text, setText] = useState("");
  const again = () => client.invalidateQueries({ queryKey: PEOPLE_KEY });
  const save = useMutation({
    mutationFn: () => leaveNote(share, text),
    onSuccess: (outcome) => {
      if (outcome.saved) setText("");
      return again();
    },
  });
  const remove = useMutation({ mutationFn: deleteNote, onSuccess: again });
  return (
    <section className="diary-card" id="notes">
      <h2>
        <Icon name="message-square-text" /> {t("nextSession")}
      </h2>
      <p className="muted small">{t("notesLead")}</p>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <p>
          <label htmlFor={`${id}-share`}>{t("noteFor")}</label>
          <select id={`${id}-share`} value={share} onChange={(event) => setShare(Number(event.target.value))}>
            {people.note_targets.map((target) => (
              <option key={target.share} value={target.share}>
                {target.name}
              </option>
            ))}
          </select>
        </p>
        <p>
          <label htmlFor={`${id}-text`}>{t("note")}</label>
          <textarea
            id={`${id}-text`}
            rows={3}
            maxLength={2000}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        </p>
        <Said outcome={save.data} />
        {(save.isError || remove.isError) && (
          <p className="note" role="alert">
            {t("noteFailed")}
          </p>
        )}
        <button type="submit" disabled={save.isPending}>
          {t("leaveNote")}
        </button>
      </form>
      {people.notes.length > 0 && (
        <ul className="small">
          {people.notes.map((note) => (
            <li key={note.id}>
              {numericDay(note.at.slice(0, 10))}: {note.text}{" "}
              <button
                type="button"
                className="link-button"
                disabled={remove.isPending}
                onClick={() => remove.mutate(note.id)}
              >
                {t("deleteNote")}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
