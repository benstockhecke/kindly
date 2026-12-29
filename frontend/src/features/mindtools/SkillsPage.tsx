// The skills kit (ADR-0042, DBT): the person's own collection of what helps at which tension. It grows from
// experience: what the diary says about a skill (the server's words) and what that suggests. The texts are
// kindly's own short descriptions and replace no skills training, which the page says.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Icon } from "../../ui/Icon";
import { type Outcome, Said } from "../../ui/Said";
import { actOnSkill, addSkill, type Kit, SKILLS_KEY, type Skill, saveLimits, skillsQuery } from "./api";
import { messages } from "./messages";
import { NotSaved, State } from "./State";

const t = translator(messages);
type Run = (job: () => Promise<Outcome>) => void;

function Card({ skill, kit, children }: { skill: Skill; kit: Kit; children: React.ReactNode }) {
  return (
    <li className={skill.kit ? "skill-card is-kit" : "skill-card"}>
      <h4>
        {skill.name}
        {skill.kit && <span className="badge"> {t("inKit")}</span>}
      </h4>
      {skill.text && <p>{skill.text}</p>}
      {skill.caution && <p className="caution">⚠ {kit.caution}</p>}
      {skill.kit && skill.key === "breathe" && (
        <p>
          <a href="/mind/tension/breathe/">{t("toBreathing")}</a>
        </p>
      )}
      {skill.seen && <p className="skill-seen">{skill.seen}</p>}
      <div className="skill-card-actions">{children}</div>
    </li>
  );
}

function Limits({ kit, busy, run }: { kit: Kit; busy: boolean; run: Run }) {
  const [mid, setMid] = useState(String(kit.mid));
  const [high, setHigh] = useState(String(kit.high));
  return (
    <details className="diary-card limits-box">
      <summary>
        {t("limits")} <span className="muted small">({t("limitsNow", { mid: kit.mid, high: kit.high })})</span>
      </summary>
      <form
        className="limits-form"
        onSubmit={(event) => {
          event.preventDefault();
          run(() => saveLimits(Number(mid), Number(high)));
        }}
      >
        <label htmlFor="limit-mid">{t("midFrom")}</label>{" "}
        <input
          type="number"
          id="limit-mid"
          min={1}
          max={98}
          value={mid}
          onChange={(event) => setMid(event.target.value)}
        />{" "}
        <label htmlFor="limit-high">{t("highFrom")}</label>{" "}
        <input
          type="number"
          id="limit-high"
          min={2}
          max={99}
          value={high}
          onChange={(event) => setHigh(event.target.value)}
        />{" "}
        <button type="submit" className="button-secondary" disabled={busy}>
          {t("saveLimits")}
        </button>
      </form>
      <p className="muted small">{t("limitsHint")}</p>
    </details>
  );
}

export function SkillsPage() {
  const client = useQueryClient();
  const query = useQuery(skillsQuery());
  usePage(t("kitTitle"));
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");
  const [zone, setZone] = useState("");
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: () => client.invalidateQueries({ queryKey: SKILLS_KEY }),
  });
  const run: Run = (job) => save.mutate(job);
  const busy = save.isPending;
  const kit = query.data;
  const brand = { brand: boot().brand };
  const into = (skill: Skill, secondary = true) => (
    <button
      type="button"
      className={secondary ? "button-secondary button-small" : "button-small"}
      aria-label={t("intoKitNamed", { name: skill.name })}
      disabled={busy}
      onClick={() => run(() => actOnSkill(skill.key, "kit_in"))}
    >
      <Icon name="plus" /> {t("intoKit")}
    </button>
  );
  const out = (skill: Skill, className: string) => (
    <button
      type="button"
      className={className}
      aria-label={t("outOfKitNamed", { name: skill.name })}
      disabled={busy}
      onClick={() => run(() => actOnSkill(skill.key, "kit_out"))}
    >
      {t("outOfKit")}
    </button>
  );
  const kitEmpty = kit ? kit.kit.length === 0 : false;
  return (
    <>
      <h1>{t("kitTitle")}</h1>
      <p className="lead-muted">{t("kitLead", brand)}</p>
      <State query={query} />
      <Said outcome={save.data} />
      <NotSaved failed={save.isError} />
      {kit && (
        <>
          {(kit.put_in.length > 0 || kit.rarely.length > 0) && (
            <section className="kit-hints" aria-labelledby="kit-hints-h">
              <h2 id="kit-hints-h">
                <Icon name="lightbulb" /> {t("fromExperience")}
              </h2>
              <ul className="kit-hint-list">
                {kit.put_in.map((skill) => (
                  <li key={skill.key}>
                    <span>
                      <strong>{skill.name}</strong> {t("helpedOften")}
                      {skill.seen && <span className="skill-seen"> {skill.seen}</span>}
                    </span>
                    {into(skill, false)}
                  </li>
                ))}
                {kit.rarely.map((skill) => (
                  <li key={skill.key}>
                    <span>
                      <strong>{skill.name}</strong> {t("helpedRarely")}
                      {skill.seen && <span className="skill-seen"> {skill.seen}</span>}
                    </span>
                    {out(skill, "button-secondary button-small")}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section className="kit" aria-labelledby="kit-h">
            <h2 id="kit-h">
              <Icon name="briefcase-medical" /> {t("inYourKit")}
            </h2>
            {kitEmpty ? (
              <p className="callout">{t("kitEmpty")}</p>
            ) : (
              kit.kit.map((group) => (
                <div key={group.zone}>
                  <h3 className="kit-zone">{group.zone}</h3>
                  <ul className="skill-cards">
                    {group.skills.map((skill) => (
                      <Card key={skill.key} skill={{ ...skill, kit: true }} kit={kit}>
                        {out(skill, "link-button")}
                      </Card>
                    ))}
                  </ul>
                </div>
              ))
            )}
            {kit.any_seen && <p className="muted small">{t("counted")}</p>}
          </section>
          <section aria-labelledby="all-h">
            <h2 id="all-h">
              {t("allSkills")}{" "}
              <button
                type="button"
                className={editing ? "button-small" : "button-secondary button-small"}
                onClick={() => setEditing(!editing)}
              >
                {editing ? t("done") : t("editList")}
              </button>
            </h2>
            {kit.all.map((group) => (
              <details key={group.zone} className="skill-zone" open={editing || kitEmpty || undefined}>
                <summary>
                  <span className="h3-like">{group.zone}</span>{" "}
                  <span className="muted small">({group.skills.length})</span>
                </summary>
                <ul className="skill-cards">
                  {group.skills.map((skill) => (
                    <Card key={skill.key} skill={skill} kit={kit}>
                      {!skill.kit && into(skill)}
                      {editing && (
                        <button
                          type="button"
                          className="link-button"
                          aria-label={t("removeNamed", { name: skill.name })}
                          disabled={busy}
                          onClick={() => run(() => actOnSkill(skill.key, "remove"))}
                        >
                          {t("removeFromList")}
                        </button>
                      )}
                    </Card>
                  ))}
                  {group.skills.length === 0 && <li className="muted">{t("noSkills")}</li>}
                </ul>
              </details>
            ))}
            {editing ? (
              <>
                <h3>{t("addOwn")}</h3>
                <form
                  className="add-skill"
                  onSubmit={(event) => {
                    event.preventDefault();
                    run(async () => {
                      const outcome = await addSkill(name, zone || (kit.zones[0]?.key ?? ""));
                      if (outcome.saved) setName(""); // refused: the name stays (request, 2026-12-13
                      return outcome;
                    });
                  }}
                >
                  <input
                    type="text"
                    maxLength={80}
                    required
                    placeholder={t("ownExample")}
                    aria-label={t("skill")}
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />{" "}
                  <select
                    aria-label={t("level")}
                    value={zone || (kit.zones[0]?.key ?? "")}
                    onChange={(event) => setZone(event.target.value)}
                  >
                    {kit.zones.map((choice) => (
                      <option key={choice.key} value={choice.key}>
                        {choice.label}
                      </option>
                    ))}
                  </select>{" "}
                  <button type="submit" disabled={busy}>
                    {t("add")}
                  </button>
                </form>
              </>
            ) : (
              <p className="small">
                <button type="button" className="link-button" onClick={() => setEditing(true)}>
                  {t("addOwn")}
                </button>
              </p>
            )}
          </section>
          <Limits key={`${kit.mid}-${kit.high}`} kit={kit} busy={busy} run={run} />
          <p className="muted small">{t("ownTexts", brand)}</p>
        </>
      )}
    </>
  );
}
