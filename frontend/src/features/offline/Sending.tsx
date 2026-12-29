// Unlock with the passkey, send what waited, lock again: used online on the page "Use offline" and in the bar that
// says entries wait, and in the offline shell when the network is back.
import { useState } from "react";
import { translator } from "../../app/i18n";
import { type Sent, send } from "../../app/offline/outbox";
import { lock, unlock, unlocked, VaultError } from "../../app/offline/vault";
import { messages } from "./messages";

const t = translator(messages);

export function sentWords(result: Sent): string[] {
  const words: string[] = [];
  if (result.sent) words.push(t("sent", { n: result.sent }));
  if (result.refused.length) words.push(t("refused", { n: result.refused.length }));
  if (result.old) words.push(t("old", { n: result.old }));
  words.push(...result.said);
  if (result.stopped === "signed-out") words.push(t("signedOut"));
  if (result.stopped === "network") words.push(t("stillOffline"));
  return words;
}

/** Sends with the key in memory if there is one; else asks for the passkey and locks again afterwards. */
export async function unlockAndSend(): Promise<Sent> {
  const already = unlocked();
  if (!already) await unlock();
  try {
    return await send();
  } finally {
    if (!already) lock();
  }
}

export function SendButton({
  onDone,
  className = "button-small",
}: {
  onDone: (words: string[]) => void;
  className?: string;
}) {
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      onDone(sentWords(await unlockAndSend()));
    } catch (problem) {
      onDone([problem instanceof VaultError && problem.why === "cancelled" ? t("cancelled") : t("failed")]);
    } finally {
      setBusy(false);
    }
  };
  return (
    <button type="button" className={className} disabled={busy} onClick={() => void run()}>
      {busy ? t("working") : t("sendNow")}
    </button>
  );
}
