// The entry of a day in women's health: bleeding and cramps, other complaints, and by phase the basal temperature
// and ovulation test (cycle, trying) or hot flushes, night sweats and what was there that day (menopause).
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { Segments } from "../../ui/Segments";
import type { DayIn, Women } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function Ticks({
  legend,
  options,
  chosen,
  onChange,
  children,
}: {
  legend: string;
  options: { key: string; label: string }[];
  chosen: string[];
  onChange: (keys: string[]) => void;
  children?: React.ReactNode;
}) {
  return (
    <fieldset className="trigger-pick">
      <legend>{legend}</legend>
      <div className="tag-choices">
        {options.map((option) => (
          <label key={option.key} className="tag-choice">
            <input
              type="checkbox"
              checked={chosen.includes(option.key)}
              onChange={(event) =>
                onChange(event.target.checked ? [...chosen, option.key] : chosen.filter((key) => key !== option.key))
              }
            />{" "}
            {option.label}
          </label>
        ))}
      </div>
      {children}
    </fieldset>
  );
}

export function DayForm({ page, busy, onSave }: { page: Women; busy: boolean; onSave: (body: DayIn) => void }) {
  const id = useId();
  const entry = page.entry;
  const [values, setValues] = useState<DayIn>({
    day: page.day,
    bleeding: entry.bleeding ?? null,
    cramps: entry.cramps ?? null,
    symptoms: entry.symptoms,
    bbt: entry.bbt,
    lh: entry.lh ?? null,
    hot_flushes: entry.hot_flushes ?? null,
    night_sweats: entry.night_sweats ?? null,
    hot_flush_severity: entry.hot_flush_severity ?? null,
    hot_flush_bother: entry.hot_flush_bother ?? null,
    triggers: entry.triggers,
  });
  const set = <K extends keyof DayIn>(key: K, value: DayIn[K]) => setValues((before) => ({ ...before, [key]: value }));
  const menopause = page.phase === "menopause";
  const strength = [t("mild"), t("moderate")];
  const bleeding = page.phase !== "postpartum" && (
    <>
      <Segments
        legend={t("bleeding")}
        name={`${id}-bleeding`}
        options={page.bleeding_levels}
        value={values.bleeding ?? null}
        onChange={(n) => set("bleeding", n)}
        wrap
      />
      {!menopause && (
        <Segments
          legend={t("cramps")}
          name={`${id}-cramps`}
          options={page.cramp_levels}
          value={values.cramps ?? null}
          onChange={(n) => set("cramps", n)}
        />
      )}
    </>
  );
  return (
    <form
      className="plan-add"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      {menopause && (
        <>
          <div className="entry-grid">
            <p>
              <label htmlFor={`${id}-hot`}>{t("hotFlushes")}</label>
              <input
                type="number"
                id={`${id}-hot`}
                min={0}
                max={50}
                inputMode="numeric"
                value={values.hot_flushes ?? ""}
                onChange={(event) => set("hot_flushes", event.target.value === "" ? null : Number(event.target.value))}
              />
            </p>
          </div>
          <Segments
            legend={t("strongest")}
            name={`${id}-severity`}
            options={[...strength, t("severe")].map((label, n) => ({ value: n + 1, label }))}
            value={values.hot_flush_severity ?? null}
            onChange={(n) => set("hot_flush_severity", n)}
          />
          <Segments
            legend={t("nightSweats")}
            name={`${id}-sweats`}
            options={[t("none"), ...strength, t("strongly")].map((label, n) => ({ value: n, label }))}
            value={values.night_sweats ?? null}
            onChange={(n) => set("night_sweats", n)}
          />
          <Segments
            legend={t("inTheWay")}
            name={`${id}-bother`}
            options={[t("notAtAll"), t("aLittle"), t("clearly"), t("strongly")].map((label, n) => ({
              value: n,
              label,
            }))}
            value={values.hot_flush_bother ?? null}
            onChange={(n) => set("hot_flush_bother", n)}
          />
          <Ticks
            legend={t("todayThere")}
            options={page.triggers}
            chosen={values.triggers}
            onChange={(keys) => set("triggers", keys)}
          >
            <p className="muted small">{t("triggersDiffer", { brand: boot().brand })}</p>
          </Ticks>
          <Ticks
            legend={t("otherComplaints")}
            options={page.symptoms}
            chosen={values.symptoms}
            onChange={(keys) => set("symptoms", keys)}
          />
          <details className="more-entry" open={Boolean(entry.bleeding) || undefined}>
            <summary>{t("bleeding")}</summary>
            {bleeding}
          </details>
        </>
      )}
      {!menopause && (
        <>
          {bleeding}
          <Ticks
            legend={t("anythingElse")}
            options={page.symptoms}
            chosen={values.symptoms}
            onChange={(keys) => set("symptoms", keys)}
          />
        </>
      )}
      {(page.phase === "cycle" || page.phase === "trying") && (
        <div className="entry-grid" data-advanced={page.phase === "trying" ? undefined : ""}>
          <p>
            <label htmlFor={`${id}-bbt`}>{t("bbt")}</label>
            <input
              type="text"
              inputMode="decimal"
              id={`${id}-bbt`}
              placeholder="36,45"
              aria-describedby={page.entry.bbt_disturbed ? `${id}-bbt-off` : undefined}
              value={values.bbt}
              onChange={(event) => set("bbt", event.target.value)}
            />
            {page.entry.bbt_disturbed && (
              <>
                <br />
                <span className="muted small" id={`${id}-bbt-off`}>
                  {t("bbtDisturbed")}
                </span>
              </>
            )}
          </p>
          <p>
            <label htmlFor={`${id}-lh`}>{t("lh")}</label>
            <select
              id={`${id}-lh`}
              value={values.lh ?? ""}
              onChange={(event) => set("lh", event.target.value === "" ? null : Number(event.target.value))}
            >
              <option value="">–</option>
              <option value="0">{t("negative")}</option>
              <option value="1">{t("positive")}</option>
            </select>
          </p>
        </div>
      )}
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}
