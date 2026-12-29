// "Correct" under a night of the list, in the words of nights (the box itself: ui/FixBox.tsx).
import { translator } from "../../app/i18n";
import { type FixActions, FixBox, type FixTexts } from "../../ui/FixBox";
import type { NightRow } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export type { FixActions };

const TEXTS = (): FixTexts => ({
  correct: t("correct"),
  twoPieces: t("twoPieces"),
  joinBefore: (values) => t("joinBefore", values),
  notThisOne: t("notThisNight"),
  takeOut: (values) => t("takeOut", values),
});

export function NightsFix({ row, actions }: { row: NightRow; actions: FixActions }) {
  return <FixBox row={row} actions={actions} texts={TEXTS()} />;
}
