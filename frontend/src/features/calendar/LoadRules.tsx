// Appointments that never count as load (request, 2026-12-20: daily routines like "Duschen" or "Abendroutine" happen
// anyway and rather hold time than make the day longer). The person, kindly's assistant and the personal assistant
// keep the beginnings of their titles; here the person sees and changes them.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { translator } from "../../app/i18n";
import { changeLoadRules, LOAD_RULES_KEY, loadRulesQuery } from "./api";
import { messages } from "./loadMessages";
import "./calendar.css";

const t = translator(messages);

export function LoadRules() {
  const client = useQueryClient();
  const query = useQuery(loadRulesQuery());
  const [word, setWord] = useState("");
  const change = useMutation({
    mutationFn: ({ add, remove }: { add: string[]; remove: string[] }) => changeLoadRules(add, remove),
    onSuccess: (answer) => client.setQueryData(LOAD_RULES_KEY, answer),
  });
  const rules = query.data?.rules ?? [];
  const full = rules.length >= (query.data?.most ?? 40);
  const add = (event: FormEvent) => {
    event.preventDefault();
    const words = word
      .split(/[,;\n]/)
      .map((w) => w.trim())
      .filter(Boolean);
    if (words.length === 0) return;
    change.mutate({ add: words, remove: [] }, { onSuccess: () => setWord("") });
  };
  return (
    <details className="cal-load-rules">
      <summary>
        {t("title")} {rules.length > 0 && <span className="muted">({rules.length})</span>}
      </summary>
      <p className="muted">{t("lead")}</p>
      {query.isError && <p role="alert">{t("failed")}</p>}
      {rules.length > 0 ? (
        <ul>
          {rules.map((rule) => (
            <li key={rule.start}>
              <span>
                <strong>{rule.start}</strong>
                {rule.why && <span className="muted"> – {rule.why}</span>}
                {rule.by !== "person" && (
                  <small className="muted"> ({t(rule.by === "assistant" ? "byAssistant" : "byPlanner")})</small>
                )}
              </span>
              <button
                type="button"
                className="button-secondary button-small"
                aria-label={t("remove", { word: rule.start })}
                disabled={change.isPending}
                onClick={() => change.mutate({ add: [], remove: [rule.start] })}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      ) : (
        query.isSuccess && <p className="muted">{t("none")}</p>
      )}
      <form onSubmit={add}>
        <label htmlFor="load-rule-new">{t("add")}</label>
        <div className="cal-load-rules-add">
          <input
            id="load-rule-new"
            value={word}
            maxLength={400}
            placeholder={t("example")}
            disabled={full || change.isPending}
            onChange={(event) => setWord(event.target.value)}
          />
          <button type="submit" className="button-secondary button-small" disabled={full || change.isPending}>
            {t("save")}
          </button>
        </div>
        {full && <p className="muted">{t("full")}</p>}
        {change.isError && <p role="alert">{t("notSaved")}</p>}
      </form>
    </details>
  );
}
