// Which method decides what belongs together when several sources record the same night or training (ADR-0016).
// Nothing is merged or lost; what the person joined or took out by hand always stays that way.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { chooseLinking, LINKING_KEY, type LinkingSection, linkingQuery } from "./api";
import { messages } from "./messages";
import { Back, NotSaved, State } from "./Shared";

const t = translator(messages);

function Section({ section }: { section: LinkingSection }) {
  const client = useQueryClient();
  const id = useId();
  const [method, setMethod] = useState(section.options.find((o) => o.selected)?.key ?? section.default);
  // every method keeps its own numbers while the person looks around
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(section.options.flatMap((o) => o.params.map((p) => [`${o.key}.${p.name}`, String(p.value)]))),
  );
  const save = useMutation({
    mutationFn: () => {
      const chosen = section.options.find((o) => o.key === method);
      const params = Object.fromEntries(
        (chosen?.params ?? []).map((p) => [p.name, Number(values[`${method}.${p.name}`])]),
      );
      return chooseLinking(section.kind, method, params);
    },
    onSuccess: () => client.invalidateQueries({ queryKey: LINKING_KEY }),
  });
  return (
    <section className="source">
      <h2>{section.label}</h2>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <fieldset>
          <legend>{t("method")}</legend>
          {section.options.map((option) => (
            <div key={option.key}>
              <p>
                <label>
                  <input
                    type="radio"
                    name={`${id}-method`}
                    value={option.key}
                    checked={method === option.key}
                    onChange={() => setMethod(option.key)}
                  />{" "}
                  <strong>{option.name}</strong>
                  {option.key === section.default && ` (${t("defaultMethod")})`}
                </label>
                <br />
                <small>
                  {option.description} {t("version", { version: option.version })}{" "}
                  {option.reference && (
                    <a href={option.reference} rel="noopener noreferrer">
                      {t("whereFrom")}
                    </a>
                  )}
                </small>
              </p>
              {option.params.map((param) => (
                <p key={param.name}>
                  <label>
                    {param.label} ({option.name}):{" "}
                    <input
                      type="number"
                      min={param.minimum}
                      max={param.maximum}
                      step={1}
                      required={method === option.key}
                      value={values[`${option.key}.${param.name}`] ?? ""}
                      onChange={(event) =>
                        setValues((before) => ({ ...before, [`${option.key}.${param.name}`]: event.target.value }))
                      }
                    />{" "}
                    {param.unit}
                  </label>
                </p>
              ))}
            </div>
          ))}
        </fieldset>
        <Said outcome={save.data} />
        <NotSaved failed={save.isError} />
        <button type="submit" disabled={save.isPending}>
          {t("save")}
        </button>
      </form>
    </section>
  );
}

export function LinkingPage() {
  const query = useQuery(linkingQuery());
  usePage(t("linking"));
  const found = query.data;
  return (
    <>
      <Back href={found?.back} />
      <h1>{t("linking")}</h1>
      <p>{t("linkingLead", { brand: boot().brand })}</p>
      <State query={query} />
      {found?.sections.map((section) => (
        <Section key={section.kind} section={section} />
      ))}
    </>
  );
}
