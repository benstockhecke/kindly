// The page of one topic (ADR-0067). request, 2026-12-07: one comes here when the topic is on one's mind; so first how
// one is right now, then where one stands, what one has done, and concrete help. "What could do you good
// today" (Zielgruppen Z4) asks first and then gives options with reasons: no traffic light, no "must not".
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Example } from "../../ui/Example";
import { Icon } from "../../ui/Icon";
import { Said } from "../../ui/Said";
import { Slider } from "../../ui/Slider";
import { Tiles } from "../../ui/Tiles";
import { checkIn, type GoodToday, sayFeel, type Theme, themeQuery } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function CheckIn({ theme }: { theme: Theme }) {
  const id = useId();
  const [ratings, setRatings] = useState<Record<string, number | null>>({});
  const save = useMutation({
    mutationFn: () =>
      checkIn(
        Object.fromEntries(Object.entries(ratings).filter((entry): entry is [string, number] => entry[1] !== null)),
      ),
    onSuccess: (outcome) => {
      if (outcome.saved) setRatings({});
    },
  });
  return (
    <section className="card theme-now">
      <h2>{t("howNow")}</h2>
      <form
        className="w-form w-checkin"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        {theme.checkin.map((scale) => (
          <Slider
            key={scale.key}
            id={`${id}-${scale.key}`}
            scale={scale}
            value={ratings[scale.key] ?? null}
            onChange={(value) => setRatings((before) => ({ ...before, [scale.key]: value }))}
          />
        ))}
        <Said outcome={save.data} />
        {save.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <div className="w-form-row">
          <a href={theme.diary}>{t("moreInDiary")}</a>
          <button type="submit" disabled={save.isPending}>
            {t("save")}
          </button>
        </div>
      </form>
    </section>
  );
}

function Good({ good, busy, onFeel }: { good: GoodToday; busy: boolean; onFeel: (feel: number) => void }) {
  const asked = good.feel !== null && good.feel !== undefined;
  return (
    <section className="card good-today" aria-labelledby="good-today">
      <h2 id="good-today">{t("goodToday")}</h2>
      <fieldset className="choice-row good-today-ask">
        <legend>{t("howFeel")}</legend>
        {good.feelings.map((feeling) => (
          <button
            key={feeling.value}
            type="button"
            className="chip"
            aria-pressed={good.feel === feeling.value}
            disabled={busy}
            onClick={() => onFeel(feeling.value)}
          >
            {feeling.label}
          </button>
        ))}
      </fieldset>
      {asked ? (
        <>
          <ul className="good-today-options">
            {good.options.map((option) => (
              <li key={option.title}>
                <strong>{option.title}</strong> – {option.text}
              </li>
            ))}
          </ul>
          {good.reasons && (
            <p className="small">
              {t("fromData")} {good.reasons}
            </p>
          )}
          {good.differs && <p className="small">{t("differs")}</p>}
          <p className="muted small">{t("optionsNot")}</p>
        </>
      ) : (
        <p className="muted small">{t("answerFirst")}</p>
      )}
    </section>
  );
}

export function ThemePage({ name }: { name: string }) {
  const client = useQueryClient();
  const query = useQuery(themeQuery(name));
  const theme = query.data;
  usePage(theme?.title ?? t("topics"));
  const feel = useMutation({
    mutationFn: sayFeel,
    onSuccess: () => client.invalidateQueries({ queryKey: ["home", "topics", name] }),
  });
  return (
    <>
      <h1>{theme?.title ?? t("topics")}</h1>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!theme && query.isPending && <p className="muted">{t("loading")}</p>}
      {theme && (
        <>
          {theme.checkin.length > 0 ? (
            <CheckIn theme={theme} />
          ) : (
            theme.entry && (
              <p>
                <a className="button" href={theme.entry.href}>
                  <Icon name="plus" /> {theme.entry.label}
                </a>
              </p>
            )
          )}
          {theme.good_today && <Good good={theme.good_today} busy={feel.isPending} onFeel={feel.mutate} />}
          <div className="theme-grid">
            {theme.has_numbers && (
              <section className="card theme-numbers">
                <h2>{t("whereYouStand")}</h2>
                {theme.numbers.length > 0 ? (
                  <>
                    <ul className="plain-list theme-values">
                      {theme.numbers.map((number) => (
                        <li key={number.href}>
                          <a href={number.href}>{number.name}</a>{" "}
                          {(number.line || number.dots.length > 0) && (
                            <svg className="theme-spark" viewBox="0 0 96 24" aria-hidden="true" focusable="false">
                              {number.line ? (
                                <polyline points={number.line} />
                              ) : (
                                number.dots.map(([x, y]) => <circle key={`${x}-${y}`} cx={x} cy={y} r={2.5} />)
                              )}
                            </svg>
                          )}{" "}
                          <strong>{number.value}</strong>
                          {number.before && <span className="muted small"> {number.before}</span>}
                        </li>
                      ))}
                    </ul>
                    <p className="muted small">{t("fourWeeks")}</p>
                  </>
                ) : (
                  <>
                    <p className="muted">{t("noValues")}</p>
                    <Example />
                  </>
                )}
              </section>
            )}
            <section className="card theme-done">
              <h2>{t("whatDone")}</h2>
              {theme.recent.length > 0 ? (
                <ul className="plain-list">
                  {theme.recent.map((done, n) => (
                    // biome-ignore lint/suspicious/noArrayIndexKey: two entries of a day can read the same
                    <li key={`${done.day}-${n}`}>
                      <Icon name={done.icon} /> <span className="muted small">{done.day}</span> {done.text}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">{t("nothingDone")}</p>
              )}
            </section>
          </div>
          {theme.tools.length > 0 && (
            <>
              <h2>{t("whatHelps")}</h2>
              <Tiles tiles={theme.tools} />
            </>
          )}
          {theme.presets.length > 0 && (
            <>
              <h2>{t("tryOut")}</h2>
              <ul className="plain-list">
                {theme.presets.map((preset) => (
                  <li key={preset.href}>
                    <a href={preset.href}>{preset.label}</a>
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </>
  );
}
