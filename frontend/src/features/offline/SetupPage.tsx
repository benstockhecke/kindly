// "Use offline" (ADR-0163): set up this device (a passkey with PRF, a key pair, the package), see its state, send
// what waits, remove it here or on another device.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { boot } from "../../app/boot";
import { dateTime } from "../../app/format";
import { translator } from "../../app/i18n";
import { refreshPackage } from "../../app/offline/package";
import type { Meta } from "../../app/offline/store";
import { meta, onChange, setUp, supported, touched, VaultError, wipe } from "../../app/offline/vault";
import { usePage } from "../../app/page";
import { DEVICES_KEY, deviceLabel, devicesQuery, registerDevice, removeDevice } from "./api";
import { messages } from "./messages";
import { SendButton } from "./Sending";

const t = translator(messages);
const brand = () => ({ brand: boot().brand });

function useMeta(): Meta | undefined | null {
  const [found, setFound] = useState<Meta | undefined | null>(null); // null: not read yet
  useEffect(() => {
    let current = true;
    const read = () => void meta().then((value) => current && setFound(value));
    read();
    const stop = onChange(read);
    return () => {
      current = false;
      stop();
    };
  }, []);
  return found;
}

function Words({ words }: { words: string[] }) {
  if (!words.length) return null;
  return (
    <ul className="messages" aria-live="polite">
      {words.map((word) => (
        <li key={word} className="message message-info">
          {word}
        </li>
      ))}
    </ul>
  );
}

function Here({ found, onWords }: { found: Meta; onWords: (words: string[]) => void }) {
  const client = useQueryClient();
  const [asking, setAsking] = useState(false);
  const sync = useMutation({
    mutationFn: async () => {
      await refreshPackage(client);
      await touched();
    },
    onSuccess: () => onWords([t("synced")]),
    onError: () => onWords([t("failed")]),
  });
  const remove = useMutation({
    mutationFn: async () => {
      await removeDevice(found.device).catch(() => undefined); // gone at the server already: deleted here anyway
      await wipe();
    },
    onSuccess: () => {
      onWords([t("removedHere"), t("passkeyStays", brand())]);
      void client.invalidateQueries({ queryKey: DEVICES_KEY });
    },
  });
  return (
    <section className="card">
      <h2>{t("readyHere")}</h2>
      <p className="muted small">
        {t("since", { day: dateTime(found.created) })} · {t("lastSync", { when: dateTime(found.refreshed) })}
      </p>
      {found.pending > 0 && (
        <p>
          <strong>{found.pending === 1 ? t("pendingOne") : t("pending", { n: found.pending })}</strong>{" "}
          <SendButton onDone={onWords} />
        </p>
      )}
      <p className="actions">
        <button
          type="button"
          className="button-secondary button-small"
          disabled={sync.isPending}
          onClick={() => sync.mutate()}
        >
          {sync.isPending ? t("working") : t("syncNow")}
        </button>{" "}
        {asking ? (
          <span role="alert">
            {t("removeAsk")}{" "}
            <button
              type="button"
              className="button-small danger"
              disabled={remove.isPending}
              onClick={() => remove.mutate()}
            >
              {t("yesRemove")}
            </button>{" "}
            <button type="button" className="button-secondary button-small" onClick={() => setAsking(false)}>
              {t("cancel")}
            </button>
          </span>
        ) : (
          <button type="button" className="link-button danger" onClick={() => setAsking(true)}>
            {t("removeHere")}
          </button>
        )}
      </p>
    </section>
  );
}

function SetUp({ onWords }: { onWords: (words: string[]) => void }) {
  const client = useQueryClient();
  const go = useMutation({
    mutationFn: async () => {
      const device = crypto.randomUUID();
      const label = deviceLabel(navigator.userAgent);
      await setUp(device, `${boot().brand} offline${label ? ` · ${label}` : ""}`);
      try {
        await registerDevice(device, label);
      } catch (problem) {
        await wipe(); // not known to the server: it could not be removed from elsewhere, so it is not kept
        throw problem;
      }
      await refreshPackage(client);
      await touched();
    },
    onSuccess: () => void client.invalidateQueries({ queryKey: DEVICES_KEY }),
    onError: (problem) => {
      const why = problem instanceof VaultError ? problem.why : "failed";
      onWords([
        why === "no-prf"
          ? t("noPrf")
          : why === "unsupported"
            ? t("unsupported")
            : why === "cancelled"
              ? t("cancelled")
              : t("failed"),
      ]);
    },
  });
  return (
    <section className="card">
      <p className="muted small">{t("setUpNote")}</p>
      <button type="button" disabled={go.isPending} onClick={() => go.mutate()}>
        {go.isPending ? t("working") : t("setUp")}
      </button>
    </section>
  );
}

function Devices({ here }: { here: string }) {
  const client = useQueryClient();
  const query = useQuery(devicesQuery());
  const remove = useMutation({
    mutationFn: removeDevice,
    onSuccess: () => void client.invalidateQueries({ queryKey: DEVICES_KEY }),
  });
  const list = query.data ?? [];
  return (
    <section>
      <h2>{t("devices")}</h2>
      {query.isSuccess && list.length === 0 && <p className="muted">{t("noDevices")}</p>}
      <ul className="plain-list">
        {list.map((device) => (
          <li key={device.device}>
            <strong>{device.label || "–"}</strong>
            {device.device === here && ` (${t("thisDevice")})`}{" "}
            <span className="muted small">{t("deviceLine", { created: device.created, seen: device.seen })}</span>{" "}
            {device.device !== here && (
              <button
                type="button"
                className="link-button danger"
                disabled={remove.isPending}
                onClick={() => remove.mutate(device.device)}
              >
                {t("removeDevice")}
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function SetupPage() {
  const found = useMeta();
  const [words, setWords] = useState<string[]>([]);
  usePage(t("title"));
  const allowed = boot().offline_use;
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead")}</p>
      <Words words={words} />
      {!allowed && <p className="callout">{t("notForYou")}</p>}
      {allowed && !supported() && <p className="callout">{t("unsupported")}</p>}
      {allowed && supported() && found === undefined && <SetUp onWords={setWords} />}
      {allowed && found && <Here found={found} onWords={setWords} />}
      <h2>{t("whatKept")}</h2>
      <p>{t("keptList")}</p>
      <p className="muted small">{t("rules")}</p>
      {allowed && <Devices here={found?.device ?? ""} />}
    </>
  );
}
