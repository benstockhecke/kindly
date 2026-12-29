// "Correct" under an entry that sources recorded together (ADR-0016): count it as one with the entry before, or
// take one recording out of it. The person's own decisions outrank the linking method. The words differ between
// nights and trainings: the feature hands them in.
import { clock, numericDay } from "../app/format";
import { Icon } from "./Icon";

export interface Linked {
  records: number[];
  members: { record: number; source: string; start: string | null; end: string | null }[];
  join_with: { records: number[]; day: string; start: string; end: string } | null;
}

export interface FixActions {
  busy: boolean;
  join: (groups: number[][]) => void;
  separate: (record: number, members: number[]) => void;
}

export interface FixTexts {
  correct: string;
  twoPieces: string;
  joinBefore: (values: { day: string; start: string; end: string }) => string;
  notThisOne: string;
  takeOut: (values: { source: string; start: string; end: string }) => string;
}

const time = (moment: string | null) => (moment ? clock(moment) : "–");

/** Whether there is anything to correct: an entry just before, or more than one recording. */
export function fixable(row: Linked): boolean {
  return row.join_with !== null || row.members.length > 1;
}

export function FixBox({ row, actions, texts }: { row: Linked; actions: FixActions; texts: FixTexts }) {
  const offer = row.join_with;
  return (
    <details className="fix-box">
      <summary>
        <Icon name="pencil" /> {texts.correct}
      </summary>
      {offer && (
        <div className="fix-option">
          <p>{texts.twoPieces}</p>
          <button
            type="button"
            className="button-secondary button-small"
            disabled={actions.busy}
            onClick={() => actions.join([row.records, offer.records])}
          >
            <Icon name="link-2" />{" "}
            {texts.joinBefore({ day: numericDay(offer.day), start: clock(offer.start), end: clock(offer.end) })}
          </button>
        </div>
      )}
      {row.members.length > 1 && (
        <div className="fix-option">
          <p>{texts.notThisOne}</p>
          <div className="action-row">
            {row.members.map((member) => (
              <button
                key={member.record}
                type="button"
                className="button-secondary button-small"
                disabled={actions.busy}
                onClick={() => actions.separate(member.record, row.records)}
              >
                {texts.takeOut({ source: member.source, start: time(member.start), end: time(member.end) })}
              </button>
            ))}
          </div>
        </div>
      )}
    </details>
  );
}
