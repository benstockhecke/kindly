// Today (ADR-0041): how are you right now (a moment), today's entries, and the look back on the day. After an
// entry the server may add a calm pointer (own skills at high tension, the line to help after strong urges):
// never a block, nothing is sent anywhere.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useArrival } from "../../app/arrive";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { Slider } from "../../ui/Slider";
import { DIARY_KEY, deleteEntry, given, saveMoment, saveReview, type Today, todayQuery } from "./api";
import { messages } from "./messages";
import { EntryItem, SkillsUsed, State, Words } from "./parts";

const t = translator(messages);
type Run = (job: () => Promise<Outcome>, done?: () => void) => void;

function MomentForm({ page, busy, run }: { page: Today; busy: boolean; run: Run }) {
  const id = useId();
  const [ratings, setRatings] = useState<Record<string, number | null>>({});
  const [emotions, setEmotions] = useState<string[]>([]);
  const [context, setContext] = useState<string[]>([]);
  const [skills, setSkills] = useState<string[]>([]);
  const [helped, setHelped] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [at, setAt] = useState("");
  return (
    <section className="diary-card">
      <h2>{t("howNow")}</h2>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          run(() => saveMoment({ ratings: given(ratings), emotions, context, skills, helped, note, at }));
        }}
      >
        <div className="scale-row">
          {page.moment_scales.map((scale) => (
            <Slider
              key={scale.key}
              id={`now-${scale.key}`} // a link names it: "+ Enter" → "Pain" leads to "#now-pain.now"
              scale={scale}
              value={ratings[scale.key] ?? null}
              onChange={(value) => setRatings((before) => ({ ...before, [scale.key]: value }))}
            />
          ))}
        </div>
        <div className="diary-extras">
          <details className="diary-more">
            <summary>{t("feelings")}</summary>
            <Words className="feeling-groups" groups={page.emotions} chosen={emotions} onChange={setEmotions} />
          </details>
          {page.skills && (
            <SkillsUsed
              name={`${id}-m`}
              groups={page.skills}
              chosen={skills}
              helped={helped}
              onChange={(chosen, did) => {
                setSkills(chosen);
                setHelped(did);
              }}
            />
          )}
          <details className="diary-more">
            <summary>{t("goingOn")}</summary>
            <div className="tag-list">
              {page.context.map((word) => (
                <label key={word.key} className="tag-choice">
                  <input
                    type="checkbox"
                    checked={context.includes(word.key)}
                    onChange={(event) =>
                      setContext((before) =>
                        event.target.checked ? [...before, word.key] : before.filter((key) => key !== word.key),
                      )
                    }
                  />{" "}
                  {word.label}
                </label>
              ))}
            </div>
          </details>
          <details className="diary-more">
            <summary>{t("note")}</summary>
            <textarea
              rows={3}
              maxLength={5000}
              aria-label={t("noteLabel")}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </details>
          <details className="diary-more">
            <summary>{t("anotherTime")}</summary>
            <input
              type="datetime-local"
              max={page.now}
              aria-label={t("time")}
              value={at}
              onChange={(event) => setAt(event.target.value)}
            />
          </details>
        </div>
        <button type="submit" disabled={busy}>
          {t("save")}
        </button>
      </form>
    </section>
  );
}

function ReviewForm({ page, open, busy, run }: { page: Today; open: boolean; busy: boolean; run: Run }) {
  const id = useId();
  const [day, setDay] = useState(page.today);
  const [ratings, setRatings] = useState<Record<string, number | null>>(() =>
    Object.fromEntries(page.day_scales.map((scale) => [scale.key, scale.value ?? null])),
  );
  const [levels, setLevels] = useState<Record<string, number | null>>(() =>
    Object.fromEntries(page.day_levels.map((level) => [level.key, level.value ?? null])),
  );
  const [texts, setTexts] = useState<Record<string, string>>(() =>
    Object.fromEntries(page.day_texts.map((text) => [text.key, text.value])),
  );
  const [skills, setSkills] = useState(page.day_skills);
  const [helped, setHelped] = useState<number | null>(page.day_helped ?? null);
  const [note, setNote] = useState(page.day_note);
  return (
    <details className="diary-card" open={open || undefined} id="review">
      <summary className="diary-review-summary">
        <span className="h2-like">{t("lookingBack")}</span>{" "}
        <span className="muted">
          {page.reviewed ? `✓ ${t("doneToday")}` : page.evening ? t("aMinute") : t("bestEvening")}
        </span>
      </summary>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          run(() => saveReview({ day, ratings: { ...given(ratings), ...given(levels) }, texts, skills, helped, note }));
        }}
      >
        <p className="own-when">
          <label htmlFor={`${id}-day`}>{t("day")}</label>{" "}
          <input
            type="date"
            id={`${id}-day`}
            max={page.today}
            value={day}
            onChange={(event) => setDay(event.target.value)}
          />
        </p>
        <div className="scale-row">
          {page.day_scales.map((scale) => (
            <Slider
              key={scale.key}
              id={`${id}-${scale.key}`}
              scale={scale}
              value={ratings[scale.key] ?? null}
              onChange={(value) => setRatings((before) => ({ ...before, [scale.key]: value }))}
            />
          ))}
        </div>
        {page.day_texts.map((text) => (
          <p key={text.key}>
            <label htmlFor={`${id}-${text.key}`}>{text.text}</label>
            <textarea
              id={`${id}-${text.key}`}
              rows={2}
              maxLength={2000}
              value={texts[text.key] ?? ""}
              onChange={(event) => setTexts((before) => ({ ...before, [text.key]: event.target.value }))}
            />
          </p>
        ))}
        <div className="diary-extras">
          {page.skills && (
            <SkillsUsed
              name={`${id}-d`}
              groups={page.skills}
              chosen={skills}
              helped={helped}
              onChange={(chosen, did) => {
                setSkills(chosen);
                setHelped(did);
              }}
            />
          )}
          {page.day_levels.length > 0 && (
            <details className="diary-more">
              <summary>{t("urges")}</summary>
              <p className="hint">{t("urgesHint")}</p>
              {page.day_levels.map((level) => {
                const options = level.yesno ? [0, 1] : Array.from({ length: level.maximum + 1 }, (_, n) => n);
                return (
                  <div
                    key={level.key}
                    className="level-row"
                    role="radiogroup"
                    aria-labelledby={`${id}-${level.key}-label`}
                  >
                    <span className="level-label" id={`${id}-${level.key}-label`}>
                      {level.text}
                    </span>
                    <span className="level-options">
                      {!level.yesno && <span className="muted level-anchor">{level.low}</span>}
                      {options.map((option) => (
                        <label key={option}>
                          {" "}
                          <input
                            type="radio"
                            name={`${id}-${level.key}`}
                            checked={levels[level.key] === option}
                            onChange={() => setLevels((before) => ({ ...before, [level.key]: option }))}
                          />{" "}
                          {level.yesno ? (option ? t("yes") : t("no")) : option}
                        </label>
                      ))}
                      {!level.yesno && <span className="muted level-anchor"> {level.high}</span>}
                    </span>
                  </div>
                );
              })}
            </details>
          )}
          <details className="diary-more" open={Boolean(page.day_note) || undefined}>
            <summary>{t("note")}</summary>
            <textarea
              rows={3}
              maxLength={5000}
              aria-label={t("noteLabel")}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </details>
        </div>
        <p className="hint">{page.reviewed ? t("alreadyLooked") : t("oneLookBack")}</p>
        <button type="submit" disabled={busy}>
          {t("save")}
        </button>
      </form>
    </details>
  );
}

export function TodayPage({ review }: { review: boolean }) {
  const client = useQueryClient();
  const query = useQuery(todayQuery());
  usePage(t("title"));
  const [version, setVersion] = useState(0); // the forms start anew from what is stored
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: DIARY_KEY });
      if (outcome.saved) setVersion((n) => n + 1);
    },
  });
  const run: Run = (job) => save.mutate(job);
  const page = query.data;
  useArrival(Boolean(page));
  return (
    <>
      <h1>{t("title")}</h1>
      <State query={query} />
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {page && (
        <>
          <MomentForm key={`m-${version}`} page={page} busy={save.isPending} run={run} />
          {page.todays.length > 0 && (
            <section className="diary-today">
              <h2>{t("todaySoFar")}</h2>
              <ul className="diary-entries">
                {page.todays.map((entry) => (
                  <EntryItem
                    key={entry.key}
                    entry={entry}
                    busy={save.isPending}
                    onDelete={(key) => run(() => deleteEntry(key))}
                  />
                ))}
              </ul>
              <p>
                <a href="/mind/diary/history/">{t("allDays")}</a>
              </p>
            </section>
          )}
          <ReviewForm key={`d-${version}`} page={page} open={review} busy={save.isPending} run={run} />
          {/* the line to help, always at the foot of the diary: the server's own template */}
          {/* biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own template, nothing a person typed */}
          <div dangerouslySetInnerHTML={{ __html: page.help }} />
        </>
      )}
    </>
  );
}
