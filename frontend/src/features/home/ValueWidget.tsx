// One value on the start page: the number, its rating in words and the small curve. The words come from the
// server (health.assess: one place for the product's statements); the app draws the curve.
import { translator } from "../../app/i18n";
import type { ValueBody } from "./api";
import { messages } from "./messages";
import { Spark } from "./Spark";

const t = translator(messages);

export function ValueWidget({ body }: { body: ValueBody }) {
  return (
    <a href={body.href} className="w-value-link" aria-label={body.sentence}>
      <span className="w-label">{body.label}</span>
      <span className="w-value">{body.value ?? "–"}</span>
      {body.words && (
        <span className={`w-rating w-rating--${body.tone}`}>
          {body.words}
          {body.guideline && `, ${t("but")} ${body.guideline}`}
        </span>
      )}
      <span className="w-meta">{body.meta}</span>
      <Spark body={body} />
      <span className="w-spark-note">
        {t(body.days === 1 ? "oneDay" : "days", { n: body.days })}
        {body.usual && (
          <>
            {" · "}
            <i className="spark-swatch" aria-hidden="true" />
            {t("usual", { range: body.usual })}
          </>
        )}
      </span>
    </a>
  );
}
