// The start page in the app (ADR-0024, ADR-0162): the greeting, what waits for the person, and the widgets on
// their grid. The kinds of widgets move one after the other (src/home/api.py: MOVED); one that has not moved
// yet says so. Arranging the page comes with the last of them.

import { useQuery } from "@tanstack/react-query";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { AdviceWidget } from "./AdviceWidget";
import { AnalysisWidget, ChartMissing, ChartWidget, ConnectionsWidget, NormalRangeWidget } from "./AnalysisWidgets";
import { Catalog, EditPanel } from "./Arrange";
import { AssistantBoardWidget, AssistantChatWidget } from "./AssistantWidgets";
import { type Notice, startQuery, type Widget } from "./api";
import { CheckinWidget } from "./CheckinWidget";
import { CalendarWidget, TasksWidget, WeatherWidget } from "./GlanceWidgets";
import { Grid } from "./Grid";
import { MedsTodayWidget } from "./MedsTodayWidget";
import { messages } from "./messages";
import { EarlySigns, IllCard, Intro, NewsNote } from "./Notes";
import { PhoneOrder } from "./PhoneOrder";
import { QuickEntryWidget } from "./QuickEntryWidget";
import { SettingsDialog } from "./SettingsDialog";
import { SorenessWidget } from "./SorenessWidget";
import {
  PatternsWidget,
  SharesWidget,
  SleepRegularityWidget,
  SourcesWidget,
  TrendsWidget,
  WeekReviewWidget,
} from "./TextWidgets";
import { TodayWidget } from "./TodayWidget";
import { useArranging } from "./useArranging";
import { ValueWidget } from "./ValueWidget";
import "./home.css";

const t = translator(messages);
export const START_PATH = "/";

function NoticeLine({ notice }: { notice: Notice }) {
  const many = notice.count > 1 && notice.kind !== "packages" && notice.kind !== "modules";
  const text = t(`${notice.kind}${many ? "Many" : "One"}` as keyof typeof messages, {
    n: notice.count,
    brand: boot().brand,
  });
  return (
    <p className="callout home-notice">
      {text} <a href={notice.href}>{t(`${notice.kind}Link` as keyof typeof messages)}</a>
    </p>
  );
}

function Body({ widget }: { widget: Widget }) {
  const body = widget.body;
  switch (body.kind) {
    case "value":
      return <ValueWidget body={body} />;
    case "today":
      return <TodayWidget body={body} />;
    case "patterns":
      return <PatternsWidget body={body} />;
    case "trends":
      return <TrendsWidget body={body} />;
    case "sleep_regularity":
      return <SleepRegularityWidget body={body} />;
    case "week_review":
      return <WeekReviewWidget body={body} />;
    case "advice":
      return <AdviceWidget body={body} />;
    case "tasks":
      return <TasksWidget body={body} />;
    case "meds_today":
      return <MedsTodayWidget body={body} />;
    case "assistant_chat":
      return <AssistantChatWidget body={body} />;
    case "assistant_board":
      return <AssistantBoardWidget body={body} />;
    case "weather":
      return <WeatherWidget body={body} />;
    case "calendar":
      return <CalendarWidget body={body} />;
    case "shares":
      return <SharesWidget body={body} />;
    case "sources":
      return <SourcesWidget body={body} />;
    case "checkin":
      return <CheckinWidget id={widget.id} body={body} />;
    case "quick_entry":
      return <QuickEntryWidget body={body} />;
    case "soreness":
      return <SorenessWidget body={body} />;
    case "chart":
      return <ChartWidget body={body} />;
    case "chart_missing":
      return <ChartMissing body={body} />;
    case "hrv":
      return <NormalRangeWidget body={body} />;
    case "connections":
      return <ConnectionsWidget body={body} />;
    case "analysis":
      return <AnalysisWidget body={body} />;
    case "empty":
      return <p className="note">{t("valueEmpty")}</p>;
    default:
      return null; // a kind this version of the app does not know yet
  }
}

export function StartPage() {
  const query = useQuery(startQuery());
  usePage(t("title"));
  const start = query.data;
  const page = useArranging(start);
  const canCustomize = start && !start.professional;
  return (
    <>
      <div className="home-head">
        <div>
          <h1 className="greeting">{start ? start.greeting : t("title")}</h1>
          {start?.day_card && <p className="day-card">{start.day_card}</p>}
          {start?.statement && (
            <p className="day-statement">
              {start.statement.overall}
              {start.statement.notable && (
                <>
                  {" "}
                  <strong>{start.statement.notable}</strong>
                </>
              )}
              {start.statement.link && (
                <>
                  {" "}
                  <a href={start.statement.link}>{t("whatHelps")}</a>
                </>
              )}
            </p>
          )}
        </div>
        {canCustomize && (
          <button
            type="button"
            className="button-secondary"
            aria-expanded={page.open}
            aria-controls="home-customize"
            onClick={page.toggle}
          >
            {t(page.open ? "done" : "customize")}
          </button>
        )}
      </div>
      {canCustomize && page.open && (
        <EditPanel
          fixed={page.fixed}
          narrow={page.narrow}
          viewMode={start.view_mode}
          back={`${START_PATH}?edit=1`}
          status={page.status}
          onAdd={page.catalog.show}
          onCompact={page.compact}
        >
          {!page.fixed && (
            <PhoneOrder widgets={start.widgets} open={page.narrow} busy={page.phone.busy} onOrder={page.phone.order} />
          )}
        </EditPanel>
      )}
      {page.failed && (
        <p className="callout callout--problem" role="alert">
          {t("layoutFailed")}
        </p>
      )}
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!start && query.isPending && <p className="muted">{t("loading")}</p>}
      {start?.ill && <IllCard ill={start.ill} />}
      {start?.notices.map((notice) => (
        <NoticeLine key={notice.kind} notice={notice} />
      ))}
      {start?.early && <EarlySigns early={start.early} />}
      {canCustomize && start.intro && <Intro />}
      {canCustomize && (
        <>
          <Grid
            widgets={page.widgets}
            arranging={page.arranging}
            onPhone={page.onPhone}
            render={(widget) => <Body widget={widget} />}
          />
          <Catalog
            open={page.catalog.open}
            kinds={start.kinds}
            present={new Set(start.widgets.map((w) => w.type))}
            busy={page.catalog.busy}
            onChoose={page.catalog.choose}
            onClose={page.catalog.hide}
          />
          {page.configuring && start.options && (
            <SettingsDialog
              key={page.configuring.id}
              widget={page.configuring}
              options={start.options}
              onStep={page.arranging ? (how) => page.arranging?.onStep(page.configuring?.id ?? "", how) : undefined}
              onClose={page.closeSettings}
            />
          )}
          {start.news && <NewsNote news={start.news} />}
        </>
      )}
    </>
  );
}
