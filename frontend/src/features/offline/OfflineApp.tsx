// The app without a network (ADR-0163): what the service worker shows for any page while there is no connection.
// Not set up on this device: that nothing is lost, and help in a crisis. Set up: locked until the passkey opens
// the copy; then the pages that were kept, an entry that may wait, and locked again after 5 minutes away.
import { type QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { type AnyRouter, RouterProvider } from "@tanstack/react-router";
import { type MouseEvent, useCallback, useEffect, useRef, useState } from "react";
import { boot } from "../../app/boot";
import { dateTime } from "../../app/format";
import { translator } from "../../app/i18n";
import { restore } from "../../app/offline/copy";
import { setClient } from "../../app/offline/outbox";
import type { Meta } from "../../app/offline/store";
import { expired, lock, meta, unlock, VaultError, wipe } from "../../app/offline/vault";
import { messages } from "./messages";
import { sentWords, unlockAndSend } from "./Sending";

const t = translator(messages);
const brand = () => ({ brand: boot().brand });
export const AWAY = 5 * 60_000; // in the background this long: locked again

export const NAV: [
  path: string,
  key: "navToday" | "navMeds" | "navValues" | "navAnalyses" | "navDiary" | "navOwn" | "navIll",
][] = [
  ["/", "navToday"],
  ["/medications/", "navMeds"],
  ["/values/", "navValues"],
  ["/analysis/", "navAnalyses"],
  ["/mind/diary/", "navDiary"],
  ["/values/own/", "navOwn"],
  ["/ill/", "navIll"], // only where its page was kept (the module is on)
];

function Help() {
  if (!boot().crisis_hints) return null;
  return (
    <p className="small">
      {t("crisis")} {t("phone")} <a href="tel:08001110111">0800 111 0 111</a> · {t("emergency")}{" "}
      <a href="tel:112">112</a>
    </p>
  );
}

function Plain({ note }: { note: string }) {
  return (
    <>
      <h1>{t("noConnection")}</h1>
      <p>{t("nothingLost", brand())}</p>
      {note && <p className="callout">{note}</p>}
      <p>
        <button type="button" onClick={() => window.location.reload()}>
          {t("tryAgain")}
        </button>
      </p>
      <Help />
    </>
  );
}

type State =
  | { phase: "reading" }
  | { phase: "plain"; note: string }
  | { phase: "locked"; found: Meta; problem: string }
  | { phase: "open"; found: Meta; newest: number };

export function OfflineApp({ client, router }: { client: QueryClient; router: AnyRouter }) {
  const [state, setState] = useState<State>({ phase: "reading" });
  const [busy, setBusy] = useState(false);
  const [words, setWords] = useState<string[]>([]);
  const [online, setOnline] = useState(false);

  const read = useCallback(async () => {
    const found = await meta().catch(() => undefined);
    if (!found) return setState({ phase: "plain", note: t("notSetUp") });
    if (expired(found)) {
      await wipe();
      return setState({ phase: "plain", note: t("expired") });
    }
    setState({ phase: "locked", found, problem: "" });
  }, []);

  useEffect(() => {
    setClient(client);
    void read();
  }, [client, read]);

  const close = useCallback(() => {
    lock();
    client.clear(); // nothing of the person stays in memory
    void read();
  }, [client, read]);

  // locked again after a while in the background
  useEffect(() => {
    if (state.phase !== "open") return;
    let timer = 0;
    const away = () => {
      window.clearTimeout(timer);
      if (document.visibilityState === "hidden") timer = window.setTimeout(close, AWAY);
    };
    document.addEventListener("visibilitychange", away);
    return () => {
      document.removeEventListener("visibilitychange", away);
      window.clearTimeout(timer);
    };
  }, [state.phase, close]);

  // the network is back: what waited is sent while the key is in memory
  useEffect(() => {
    const back = () => {
      setOnline(true);
      if (state.phase === "open") void unlockAndSend().then((result) => setWords(sentWords(result)));
    };
    window.addEventListener("online", back);
    return () => window.removeEventListener("online", back);
  }, [state.phase]);

  const open = async () => {
    if (state.phase !== "locked") return;
    setBusy(true);
    try {
      await unlock();
      const newest = await restore(client);
      setState({ phase: "open", found: state.found, newest });
    } catch (problem) {
      const why = problem instanceof VaultError ? problem.why : "failed";
      if (!(await meta())) return setState({ phase: "plain", note: t("expired") });
      setState({
        ...state,
        problem: why === "cancelled" ? t("cancelled") : why === "no-prf" ? t("noPrf") : t("failed"),
      });
    } finally {
      setBusy(false);
    }
  };

  // every link to a page of the app stays in the app: without a network there is no other page to load
  const follow = (event: MouseEvent<HTMLElement>) => {
    const link = (event.target as HTMLElement).closest("a");
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey)
      return;
    if (link.origin !== window.location.origin || link.target === "_blank") return;
    event.preventDefault();
    void router.navigate({ href: link.pathname + link.search + link.hash });
  };

  if (state.phase === "reading") return <p className="muted">{t("working")}</p>;
  if (state.phase === "plain") return <Plain note={state.note} />;
  if (state.phase === "locked")
    return (
      <>
        <h1>{t("locked")}</h1>
        <p>{t("unlockLead")}</p>
        {state.problem && (
          <p className="note" role="alert">
            {state.problem}
          </p>
        )}
        {state.found.pending > 0 && (
          <p>{state.found.pending === 1 ? t("pendingOne") : t("pending", { n: state.found.pending })}</p>
        )}
        <p>
          <button type="button" disabled={busy} onClick={() => void open()}>
            {busy ? t("working") : t("unlock")}
          </button>
        </p>
        <Help />
      </>
    );
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: only catches clicks on links inside, to follow them in the app
    // biome-ignore lint/a11y/useKeyWithClickEvents: links are followed by the keyboard as clicks
    <div onClick={follow}>
      <div className="callout offline-bar" role="status">
        <span>{t("offlineBar", { when: state.newest ? dateTime(state.newest) : "–" })}</span>{" "}
        <button type="button" className="button-secondary button-small" onClick={close}>
          {t("lock")}
        </button>
        {online && (
          <>
            {" "}
            {t("backOnline")}{" "}
            <button type="button" className="button-small" onClick={() => window.location.reload()}>
              {t("reload")}
            </button>
          </>
        )}
      </div>
      {words.length > 0 && (
        <ul className="messages" aria-live="polite">
          {words.map((word) => (
            <li key={word} className="message message-info">
              {word}
            </li>
          ))}
        </ul>
      )}
      <OfflineNav router={router} ill={client.getQueryCache().find({ queryKey: ["illness"] }) !== undefined} />
      <p className="muted small">{t("onlyKept")}</p>
      <QueryClientProvider client={client}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </div>
  );
}

/** The kept pages as a row of tabs: the current one marked and in view, the edge faded while there is more
 * (as static/js/tabs.js does on the server's pages, DR-06). */
function OfflineNav({ router, ill }: { router: AnyRouter; ill: boolean }) {
  const [path, setPath] = useState(() => router.state.location.pathname);
  const row = useRef<HTMLElement>(null);
  useEffect(() => router.subscribe("onResolved", () => setPath(router.state.location.pathname)), [router]);
  useEffect(() => {
    const nav = row.current;
    if (!nav) return;
    const current = nav.querySelector<HTMLElement>('[aria-current="page"]');
    if (current && nav.scrollWidth > nav.clientWidth) {
      nav.scrollLeft = current.offsetLeft - (nav.clientWidth - current.offsetWidth) / 2;
    }
    const mark = () => {
      nav.classList.toggle("more-right", nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 4);
      nav.classList.toggle("more-left", nav.scrollLeft > 4);
    };
    mark();
    nav.addEventListener("scroll", mark, { passive: true });
    window.addEventListener("resize", mark);
    return () => {
      nav.removeEventListener("scroll", mark);
      window.removeEventListener("resize", mark);
    };
  });
  return (
    <nav ref={row} className="sub-tabs" aria-label={t("navLabel")}>
      {NAV.filter(([href]) => ill || href !== "/ill/").map(([href, key]) => (
        <a key={href} href={href} aria-current={href === path ? "page" : undefined}>
          {t(key)}
        </a>
      ))}
    </nav>
  );
}
