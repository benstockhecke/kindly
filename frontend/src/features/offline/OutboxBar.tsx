// Online, on every page of the app: when entries made without a network still wait, one line says so with the
// button that unlocks and sends them (ADR-0163).
import { useEffect, useState } from "react";
import { translator } from "../../app/i18n";
import { meta, onChange } from "../../app/offline/vault";
import { messages } from "./messages";
import { SendButton } from "./Sending";

const t = translator(messages);

export function OutboxBar() {
  const [pending, setPending] = useState(0);
  const [words, setWords] = useState<string[]>([]);
  useEffect(() => {
    let current = true;
    const read = () => void meta().then((found) => current && setPending(found?.pending ?? 0));
    read();
    const stop = onChange(read);
    return () => {
      current = false;
      stop();
    };
  }, []);
  if (!pending && !words.length) return null;
  return (
    <div className="callout" role="status">
      {pending > 0 && (
        <>
          {pending === 1 ? t("pendingOne") : t("pending", { n: pending })} <SendButton onDone={setWords} />
        </>
      )}
      {words.length > 0 && <span> {words.join(" ")}</span>}
    </div>
  );
}
