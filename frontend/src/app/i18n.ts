// Texts of the app (ADR-0162): each feature keeps its own in messages.ts. A text that addresses the person has two
// forms, "du" and "sie", in the same entry; the account's choice (boot().formal) picks one. German first; other
// languages can be added per entry.
import { boot } from "./boot";

export type Text = string | { du: string; sie: string };
export interface Message {
  de: Text;
  en?: Text;
}
export type Messages = Record<string, Message>;

/** Keeps the keys' names for the compiler. */
export function defineMessages<T extends Messages>(messages: T): T {
  return messages;
}

function pick(text: Text, formal: boolean): string {
  return typeof text === "string" ? text : formal ? text.sie : text.du;
}

export type Values = Record<string, string | number>;

/** The text of ``key`` with its ``{placeholders}`` filled in. */
export function translate<T extends Messages>(messages: T, key: keyof T, values: Values = {}): string {
  const { language, formal } = boot();
  const message = messages[key] as Message;
  const text = pick((language === "en" && message.en) || message.de, formal);
  return text.replace(/\{(\w+)\}/g, (whole, name: string) => (name in values ? String(values[name]) : whole));
}

/** ``const t = translator(messages)`` at the top of a feature's file. */
export function translator<T extends Messages>(messages: T) {
  return (key: keyof T, values?: Values): string => translate(messages, key, values);
}

/** German words that address the reader informally: such a text needs both forms (tests/rules.test.ts). */
export const INFORMAL = /\b([Dd]u|[Dd]ich|[Dd]ir|[Dd]ein(?:e|en|em|er|es)?)\b/;
