// Medications (ADR-0049), or supplements on a page of their own (ADR-0063): today's plan to tick off, the current
// ones, the form, earlier ones. kindly gives no medical advice, which the page says at the top. The address
// says what the form shows: "?edit=<uid>" or "?add=medication|supplement".
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import { useArrival } from "../../app/arrive";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Refusal, refusal } from "../../ui/Refused";
import { type Outcome, Said } from "../../ui/Said";
import { type Act, actOnMed, dropPhoto, type Kind, MEDS_KEY, medQuery, medsQuery, saveMed, sendPhoto } from "./api";
import { DayIntake } from "./DayIntake";
import { MedCard } from "./MedCard";
import { MedForm, type Saving } from "./MedForm";
import { messages } from "./messages";
import { PackageHelp } from "./PackageHelp";

const t = translator(messages);
export interface MedsSearch {
  edit?: string;
  add?: Kind;
  day?: string; // a past day whose intake is entered or taken back (request, 2026-12-14
}

export function MedsPage({ only, search }: { only: Kind; search: MedsSearch }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const path = only === "supplement" ? "/medications/supplements/" : "/medications/";
  const query = useQuery(medsQuery(only, search.day ?? ""));
  const one = useQuery({ ...medQuery(search.edit ?? ""), enabled: Boolean(search.edit) });
  const supplements = only === "supplement";
  usePage(supplements ? t("supplements") : t("medications"));
  const [version, setVersion] = useState(0); // the form starts anew from what is stored
  // refused: the form keeps what was typed and marks the field that is wrong (request, 2026-12-13
  const [wrong, setWrong] = useState<Refusal | null>(null);
  const run = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: MEDS_KEY });
      if (outcome.saved) {
        setWrong(null);
        setVersion((n) => n + 1);
      }
    },
  });
  const busy = run.isPending;
  const act: Act = (uid, action, body, saved) =>
    run.mutate(async () => {
      const outcome = await actOnMed(uid, action, body);
      if (outcome.saved) saved?.();
      return outcome;
    });
  const save = ({ body, file, removePhoto }: Saving) =>
    run.mutate(async () => {
      const saved = await saveMed(search.edit ?? null, body);
      if (!saved.saved || !saved.uid) {
        setWrong(refusal(saved));
        return saved;
      }
      if (removePhoto) await dropPhoto(saved.uid);
      if (!file) {
        await navigate({ to: path, search: {} });
        return saved;
      }
      const photo = await sendPhoto(saved.uid, file);
      // with a photo the form stays open: kindly reads the package, and the name can be taken from it
      await navigate(
        photo.saved ? { to: path, search: { edit: saved.uid }, hash: "from-photo" } : { to: path, search: {} },
      );
      return { saved: photo.saved, said: photo.said };
    });
  const page = query.data;
  const editing = search.edit ? one.data : undefined;
  const adding = Boolean(search.add);
  const open = page ? Boolean(search.edit) || adding || page.current.length === 0 : false;
  // a link names the form ("#med-form", "#from-photo"): go there once it is shown
  const form = useRef<HTMLDetailsElement>(null);
  const shown = open && (!search.edit || Boolean(editing));
  useEffect(() => {
    if (shown && ["#med-form", "#from-photo"].includes(window.location.hash)) form.current?.scrollIntoView?.();
  }, [shown]);
  useArrival(Boolean(page)); // "#today" from "+ Enter": the list to tick off
  return (
    <>
      <h1>{supplements ? t("supplements") : t("medications")}</h1>
      <p className="lead-muted">{supplements ? t("supplementsLead") : t("medicationsLead", { brand: boot().brand })}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!page && query.isPending && <p className="muted">{t("loading")}</p>}
      <Said outcome={run.data} />
      {run.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {page && (
        <>
          <DayIntake
            page={page}
            act={act}
            busy={busy}
            onDay={(day) => void navigate({ to: path, search: day === page.today ? {} : { day }, hash: "today" })}
          />
          <section>
            <h2>{supplements ? t("currentSupplements") : t("currentMedications")}</h2>
            {page.current.map((med) => (
              <MedCard key={med.uid} med={med} page={page} path={path} act={act} busy={busy} />
            ))}
            {page.current.length === 0 && (
              <p className="muted">{supplements ? t("noSupplements") : t("noMedications")}</p>
            )}
          </section>
          {!search.edit && !adding && (
            <p className="add-line">
              <Link className="button-secondary button-small" to={path} search={{ add: only }} hash="med-form">
                + {supplements ? t("supplement") : t("medication")}
              </Link>
            </p>
          )}
          {shown && (
            <details className="diary-card" id="med-form" open ref={form}>
              <summary>
                <span className="h2-like">{editing ? t("change") : t("add")}</span>
              </summary>
              {editing && (
                <PackageHelp med={editing} busy={busy} act={(action, body) => act(editing.uid, action, body)} />
              )}
              <MedForm
                key={`${search.edit ?? search.add ?? "new"}-${version}`}
                page={page}
                editing={editing ?? null}
                kind={search.add ?? only}
                busy={busy}
                onSave={save}
                wrong={wrong}
                onCancel={() => void navigate({ to: path, search: {} })}
                onArchive={(action) => {
                  if (!editing) return;
                  run.mutate(async () => {
                    const outcome = await actOnMed(editing.uid, action);
                    await navigate({ to: path, search: {} });
                    return outcome;
                  });
                }}
                onDelete={() => {
                  if (!editing) return;
                  run.mutate(async () => {
                    const outcome = await actOnMed(editing.uid, "delete");
                    await navigate({ to: path, search: {} });
                    return outcome;
                  });
                }}
              />
            </details>
          )}
          {page.ended.length > 0 && (
            // the archive at the end of the page, closed (request, 2026-12-17, also in the simple view
            <details>
              <summary>
                {supplements ? t("earlierSupplements") : t("earlierMedications")} ({page.ended.length})
              </summary>
              <ul>
                {page.ended.map((med) => (
                  <li key={med.uid}>
                    {med.label} ({t("untilDay", { day: med.until })}){" "}
                    <button
                      type="button"
                      className="button-secondary button-small"
                      disabled={busy}
                      onClick={() => act(med.uid, "resume")}
                    >
                      {t("takeAgain")}
                    </button>{" "}
                    <Link to={path} search={{ edit: med.uid }} hash="med-form">
                      {t("change")}
                    </Link>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </>
      )}
    </>
  );
}
