// The crisis plan (ADR-0041): written on a good day, read when things get difficult, from top to bottom. The
// numbers to call are always at the top and need no data; then the person's skills kit, their contacts, and
// their own plan. It is stored encrypted, sent to nobody, and raises no alarm, which the page says.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { CRISIS_KEY, type Crisis, crisisQuery, saveCrisis } from "./api";
import { messages } from "./messages";
import { NotSaved, State } from "./State";

const t = translator(messages);
const call = (number: string) => `tel:${number.replace(/ /g, "")}`;

function Numbers() {
  const number = (shown: string) => (
    <>
      {" "}
      <a href={call(shown)}>{shown}</a>
    </>
  );
  return (
    <section className="crisis-numbers">
      <h2>{t("helpAnyTime")}</h2>
      <ul>
        <li>
          {t("telefonseelsorge")}
          {number("0800 111 0 111")}
          {number("0800 111 0 222")}
          {number("116 123")}
        </li>
        <li>
          {t("onCall")}
          {number("116 117")}
        </li>
        <li>
          {t("emergency")}
          {number("112")}
        </li>
      </ul>
    </section>
  );
}

function PlanForm({
  plan,
  busy,
  onSave,
}: {
  plan: Crisis;
  busy: boolean;
  onSave: (sections: Record<string, string>) => void;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(plan.sections.map((section) => [section.key, section.value])),
  );
  return (
    <form
      className="crisis-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      {plan.sections.map((section, n) => (
        <p key={section.key}>
          <label htmlFor={`c-${section.key}`}>
            {n + 1}. {section.label}
          </label>
          <textarea
            id={`c-${section.key}`}
            rows={3}
            maxLength={3000}
            value={values[section.key] ?? ""}
            onChange={(event) => setValues((before) => ({ ...before, [section.key]: event.target.value }))}
          />
        </p>
      ))}
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function CrisisPage() {
  const client = useQueryClient();
  const query = useQuery(crisisQuery());
  usePage(t("crisisTitle"));
  const [changing, setChanging] = useState(false);
  const save = useMutation({
    mutationFn: saveCrisis,
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: CRISIS_KEY });
      if (outcome.saved) setChanging(false);
    },
  });
  const plan = query.data;
  return (
    <>
      <h1>{t("crisisTitle")}</h1>
      <p className="lead-muted">{t("crisisLead")}</p>
      {/* the numbers need no data: they are there even when nothing else loads */}
      <Numbers />
      <State query={query} />
      <Said outcome={save.data} />
      <NotSaved failed={save.isError} />
      {plan && (
        <>
          {plan.unreadable && (
            <p className="note" role="alert">
              {t("crisisUnreadable")}
            </p>
          )}
          {plan.kit && (
            <section className="crisis-numbers crisis-kit">
              <h2>{t("kitTitle")}</h2>
              {plan.kit.length > 0 ? (
                <ul>
                  {plan.kit.map((skill) => (
                    <li key={skill.name}>
                      <strong>{skill.name}</strong> <span className="muted">· {skill.zone}</span>
                      {skill.text && (
                        <>
                          <br />
                          <small>{skill.text}</small>
                        </>
                      )}
                      {skill.caution && (
                        <>
                          <br />
                          <small className="muted">⚠ {plan.caution}</small>
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">{t("crisisKitEmpty")}</p>
              )}
              <p className="no-print">
                <a href="/mind/tension/skills/">{t("changeKit")}</a>
              </p>
            </section>
          )}
          {plan.people.length > 0 && (
            <section className="crisis-numbers">
              <h2>{t("myContacts")}</h2>
              <ul>
                {plan.people.map((person) => (
                  <li key={`${person.name}-${person.phone}`}>
                    <strong>{person.name}</strong>
                    {person.organisation && ` · ${person.organisation}`}
                    {person.phone && (
                      <>
                        : <a href={call(person.phone)}>{person.phone}</a>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <p className="muted no-print">
            <a href="/contacts/">{t("chooseContacts")}</a>
          </p>
          {changing || !plan.filled ? (
            <PlanForm plan={plan} busy={save.isPending} onSave={save.mutate} />
          ) : (
            <>
              <ol className="crisis-plan">
                {plan.sections.map((section) => (
                  <li key={section.key}>
                    <h2>{section.label}</h2>
                    <p>
                      {(section.value || "–").split("\n").map((line, n) => (
                        // biome-ignore lint/suspicious/noArrayIndexKey: lines of one text
                        <span key={n}>
                          {n > 0 && <br />}
                          {line}
                        </span>
                      ))}
                    </p>
                  </li>
                ))}
              </ol>
              <p className="no-print">
                <button type="button" className="link-button" onClick={() => setChanging(true)}>
                  {t("change")}
                </button>{" "}
                · {t("toPrint")}
              </p>
            </>
          )}
        </>
      )}
      <p className="muted">{t("storedEncrypted", { brand: boot().brand })}</p>
    </>
  );
}
