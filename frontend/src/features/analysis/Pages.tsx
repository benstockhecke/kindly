// The smaller analysis pages: all suggestions with their sources, energy and weight, an analysis with own
// choices, and the result of one analysis (asked again every few seconds while the worker is at it).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { type FormEvent, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Chart } from "../../ui/Chart";
import { Said } from "../../ui/Said";
import {
  ANALYSIS_KEY,
  adviceQuery,
  deleteRun,
  energyQuery,
  energyTab,
  orderAnalysis,
  type Recipe,
  recipeQuery,
  runQuery,
} from "./api";
import { ANALYSES, Back, Html, Loading, open, useInFrame } from "./Frame";
import { messages } from "./messages";
import { SuggestionCard } from "./SuggestionCard";

const t = translator(messages);
const brand = () => ({ brand: boot().brand });
const NO_PERIODS: unknown[] = [];

export function AdvicePage() {
  const query = useQuery(adviceQuery());
  const inFrame = useInFrame();
  usePage(t("whatHelps"));
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: only catches clicks on links inside, to follow them in the app
    // biome-ignore lint/a11y/useKeyWithClickEvents: links are followed by the keyboard as clicks
    <div onClick={inFrame}>
      <Back />
      <h1>{t("whatHelps")}</h1>
      <p className="lead-muted">{t("adviceLead")}</p>
      <p className="muted">{t("adviceAll", brand())}</p>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      <div className="cards">
        {query.data?.map((suggestion) => (
          <SuggestionCard key={suggestion.key} suggestion={suggestion} withText={false} />
        ))}
      </div>
    </div>
  );
}

export function EnergyWeightPage() {
  const query = useQuery(energyQuery());
  const inFrame = useInFrame();
  const [failed, setFailed] = useState(false);
  usePage(t("energyWeight"));
  const page = query.data;
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: only catches clicks on links inside, to follow them in the app
    // biome-ignore lint/a11y/useKeyWithClickEvents: links are followed by the keyboard as clicks
    <div onClick={inFrame}>
      <Back />
      <h1>{t("energyWeight")}</h1>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {page && (
        <>
          <Html html={page.document} />
          {failed && (
            <p className="note" role="alert">
              {t("notDone")}
            </p>
          )}
          {!page.has_tab && (
            <p>
              <button type="button" onClick={() => void open(energyTab(), () => setFailed(true))}>
                {t("addEnergyTab")}
              </button>
            </p>
          )}
        </>
      )}
    </div>
  );
}

function RecipeFields({ recipe, name }: { recipe: Recipe; name: string }) {
  const navigate = useNavigate();
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(recipe.fields.map((field) => [field.name, field.feature ? "" : field.value])),
  );
  const order = useMutation({
    mutationFn: () => orderAnalysis(name, values),
    onSuccess: (answer) => {
      if (answer.href) void navigate({ to: answer.href });
    },
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    order.mutate();
  };
  const errors = order.data?.errors ?? [];
  return (
    <form onSubmit={submit}>
      {errors.length > 0 && (
        <ul className="errorlist" role="alert">
          {errors.map((error) => (
            <li key={error}>{error}</li>
          ))}
        </ul>
      )}
      {order.isError && (
        <p className="note" role="alert">
          {t("notDone")}
        </p>
      )}
      {recipe.fields.map((field) => {
        const id = `id_${field.name}`;
        const change = (value: string) => setValues((before) => ({ ...before, [field.name]: value }));
        return (
          <p key={field.name}>
            <label htmlFor={id}>{field.label}</label>
            <br />
            {field.feature ? (
              <select
                id={id}
                required
                value={values[field.name] ?? ""}
                onChange={(event) => change(event.target.value)}
              >
                <option value="">–</option>
                {recipe.features.map((feature) => (
                  <option key={feature.code} value={feature.code}>
                    {feature.name}
                  </option>
                ))}
              </select>
            ) : (
              <input
                id={id}
                type="text"
                inputMode="decimal"
                value={values[field.name] ?? ""}
                onChange={(event) => change(event.target.value)}
              />
            )}
            {field.help && (
              <>
                <br />
                <small>{field.help}</small>
              </>
            )}
          </p>
        );
      })}
      <button type="submit" disabled={order.isPending}>
        {t("startAnalysis")}
      </button>
    </form>
  );
}

export function RecipePage({ name }: { name: string }) {
  const query = useQuery(recipeQuery(name));
  const inFrame = useInFrame();
  const recipe = query.data;
  usePage(recipe?.name ?? t("analyses"));
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: only catches clicks on links inside, to follow them in the app
    // biome-ignore lint/a11y/useKeyWithClickEvents: links are followed by the keyboard as clicks
    <div onClick={inFrame}>
      <Back />
      <h1>{recipe?.name ?? t("analyses")}</h1>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {recipe && (
        <>
          <p>{recipe.description}</p>
          {recipe.method && (
            <details className="method-note">
              <summary>{t("howCalculated")}</summary>
              <p>
                {recipe.method}
                {recipe.sources.length > 0 && ` ${t("studies")} `}
                {recipe.sources.map((source, n) => (
                  <span key={source.url}>
                    {n > 0 && " · "}
                    <a href={source.url} target="_blank" rel="noopener noreferrer">
                      {source.label}
                    </a>
                  </span>
                ))}
              </p>
            </details>
          )}
          {recipe.features.length > 0 ? <RecipeFields key={name} recipe={recipe} name={name} /> : <p>{t("noData")}</p>}
        </>
      )}
    </div>
  );
}

export function RunPage({ pk }: { pk: number }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery(runQuery(pk));
  const inFrame = useInFrame();
  const run = query.data;
  usePage(run?.title ?? t("analyses"));
  const remove = useMutation({
    mutationFn: () => deleteRun(pk),
    onSuccess: async (outcome) => {
      if (!outcome.saved) return;
      client.removeQueries({ queryKey: [...ANALYSIS_KEY, "run", pk] });
      await client.invalidateQueries({ queryKey: [...ANALYSIS_KEY, "overview"] });
      await navigate({ to: ANALYSES });
    },
  });
  const single = run?.charts.length === 1 && !run.charts[0]?.title;
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: only catches clicks on links inside, to follow them in the app
    // biome-ignore lint/a11y/useKeyWithClickEvents: links are followed by the keyboard as clicks
    <div onClick={inFrame}>
      <Back />
      <h1>{run?.title ?? t("analyses")}</h1>
      <Loading pending={query.isPending} failed={query.isError} retry={() => void query.refetch()} />
      {run && (
        <>
          <p className="run-meta">{run.meta}</p>
          <div aria-live="polite">
            <Html html={run.before} />
          </div>
          {single && run.charts[0] && (
            <div className="chart page-chart">
              <Chart chart={run.charts[0].chart} periods={NO_PERIODS} label={t("rangeChart")} />
            </div>
          )}
          {!single && run.charts.length > 0 && (
            <div className="band-grid">
              {run.charts.map((item) => (
                <article key={item.title} className={item.attention ? "board-card card--attention" : "board-card"}>
                  <header className="board-card-head">
                    <div className="board-card-titles">
                      <h2 className="board-card-title">{item.title}</h2>
                      <p className="board-card-sub">{item.text}</p>
                    </div>
                  </header>
                  <div className="board-card-body chart page-chart">
                    <Chart chart={item.chart} periods={NO_PERIODS} label={`${item.title}: ${t("rangeChart")}`} />
                  </div>
                </article>
              ))}
            </div>
          )}
          {run.after && <Html html={run.after} />}
          <details className="run-settings">
            <summary>{t("aboutThis")}</summary>
            <Html html={run.about} />
            <Said outcome={remove.data} />
            {remove.isError && (
              <p className="note" role="alert">
                {t("notDone")}
              </p>
            )}
            <button
              type="button"
              className="link-button danger"
              disabled={remove.isPending}
              onClick={() => remove.mutate()}
            >
              {t("deleteRun")}
            </button>
          </details>
        </>
      )}
    </div>
  );
}
