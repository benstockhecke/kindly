// The check-in (ADR-0041): the sliders of the diary on the start page (ui/Slider.tsx). Only a touched slider is
// sent: a rating the person did not give must not count. Saving empties the widget at once, as freshly loaded (Ben,
// 2026-12-21); what was entered comes back only when it could not be saved.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { translator } from "../../app/i18n";
import { Said } from "../../ui/Said";
import { Slider } from "../../ui/Slider";
import { type BodyOf, START_KEY, saveMoment } from "./api";
import { courseMessages } from "./courseMessages";
import { DayCourse } from "./DayCourse";
import { messages } from "./messages";

const t = translator(messages);
const tc = translator(courseMessages);

interface Entered {
  ratings: Record<string, number | null>; // as on the sliders, to give back
  given: Record<string, number>; // what is sent
  note: string;
}
export function CheckinWidget({ id, body }: { id: string; body: BodyOf<"checkin"> }) {
  const client = useQueryClient();
  const [ratings, setRatings] = useState<Record<string, number | null>>({});
  const [note, setNote] = useState("");
  const back = (sent: Entered) => {
    setRatings(sent.ratings);
    setNote(sent.note);
  };
  const save = useMutation({
    mutationFn: (sent: Entered) => saveMoment({ ratings: sent.given, note: sent.note }),
    onSuccess: (outcome, sent) => {
      if (!outcome.saved) return back(sent);
      if (body.course !== "none") void client.invalidateQueries({ queryKey: START_KEY }); // the new value below
    },
    onError: (_error, sent) => back(sent),
  });
  const given = Object.fromEntries(
    Object.entries(ratings).filter((entry): entry is [string, number] => entry[1] !== null),
  );
  return (
    <form
      className="w-form w-checkin"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate({ ratings, given, note: body.note ? note : "" });
        setRatings({});
        setNote("");
      }}
    >
      {body.scales.map((scale) => (
        <Slider
          key={scale.key}
          id={`${id}-${scale.key}`}
          scale={scale}
          value={ratings[scale.key] ?? null}
          onChange={(value) => setRatings((before) => ({ ...before, [scale.key]: value }))}
        />
      ))}
      {body.note && (
        // free text for the entry, kept encrypted in the diary (request, 2026-12-21
        <p className="w-note">
          <label htmlFor={`${id}-note`}>{tc("note")}</label>
          <textarea
            id={`${id}-note`}
            rows={2}
            maxLength={5000}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
        </p>
      )}
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("saveFailed")}
        </p>
      )}
      <div className="w-form-row">
        <a href={body.diary}>{t("moreInDiary")}</a>
        <button type="submit" disabled={save.isPending}>
          {t("save")}
        </button>
      </div>
      <DayCourse body={body} />
    </form>
  );
}
