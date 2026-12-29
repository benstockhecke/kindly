// The state of "Customize the page": whether the panel is open, the layout while it changes, storing every
// change at once (the server checks it and answers with the layout it stored), adding and removing widgets.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { translator } from "../../app/i18n";
import { useMedia } from "../../ui/useMedia";
import {
  addWidget,
  type KindOfWidget,
  type Place,
  START_KEY,
  type Start,
  saveLayout,
  savePhoneOrder,
  type Widget,
} from "./api";
import type { Arranging } from "./Grid";
import { compacted, NARROW, type Size, type Step, stepped, without } from "./layout";
import { messages } from "./messages";

const t = translator(messages);
const ANY: Size = { min: [1, 1], max: [12, 12] };
const placeOf = ({ id, x, y, w, h }: Widget): Place => ({ id, x, y, w, h });

/** What the server's way back asks for, once: ?edit=1 opens the panel, ?added=<id> marks a widget just added
 * (the forms of pages that have not moved lead back like this). */
function asked(): { edit: boolean; added: string | null } {
  const params = new URLSearchParams(window.location.search);
  if (!params.has("edit") && !params.has("added")) return { edit: false, added: null };
  window.history.replaceState(window.history.state, "", window.location.pathname);
  return { edit: params.get("edit") === "1", added: params.get("added") };
}

export function useArranging(start: Start | undefined) {
  const client = useQueryClient();
  const narrow = useMedia(NARROW);
  const [first] = useState(asked);
  const [open, setOpen] = useState(first.edit);
  const [catalog, setCatalog] = useState(false);
  const [pending, setPending] = useState<Place[] | null>(null); // the layout while it differs from the server's
  const [added, setAdded] = useState<string | null>(first.added);
  const [status, setStatus] = useState("");
  const [configuring, setConfiguring] = useState<string | null>(null); // the widget whose settings are open
  const fixed = start?.fixed ?? true;
  const editing = open && !narrow && !fixed && !start?.professional;
  const onPhone = open && narrow && !fixed && !start?.professional;

  // the stylesheet shows the tools and the grid's cells by this class on the body
  useEffect(() => {
    document.body.classList.toggle("home-editing", editing);
    return () => document.body.classList.remove("home-editing");
  }, [editing]);

  useEffect(() => {
    if (!added) return;
    const timer = window.setTimeout(() => setAdded(null), 4000);
    return () => window.clearTimeout(timer);
  }, [added]);

  // only the answer to the last layout sent counts: an older one arriving later would bring back an older layout
  const sent = useRef(0);
  const store = useMutation({
    mutationFn: ({ layout }: { layout: Place[]; number: number }) => saveLayout(layout),
    onSuccess: (answer, { number }) => {
      if (number !== sent.current) return;
      const stored = new Map(answer.widgets.map((place) => [place.id, place]));
      client.setQueryData<Start>(START_KEY, (before) =>
        before
          ? {
              ...before,
              widgets: before.widgets.flatMap((w) => {
                const place = stored.get(w.id);
                return place ? [{ ...w, ...place }] : [];
              }),
            }
          : before,
      );
      setPending(null);
    },
    onError: (_error, { number }) => {
      if (number === sent.current) setPending(null); // back to what the server has; the page says it was not stored
    },
  });
  // the order on a phone (request, 2026-12-18: shown at once, the server's answer counts
  const phone = useMutation({
    mutationFn: (ids: string[]) => savePhoneOrder(ids),
    onMutate: (ids) => setPhoneOrder(client, ids),
    onSuccess: (answer) => setPhoneOrder(client, answer.ids),
    onError: () => void client.invalidateQueries({ queryKey: START_KEY }),
  });
  const add = useMutation({
    mutationFn: (kind: KindOfWidget) => addWidget(kind.key),
    onSuccess: async (answer, kind) => {
      setCatalog(false);
      await client.invalidateQueries({ queryKey: START_KEY });
      setOpen(true);
      setAdded(answer.id);
      setStatus(t("added", { name: kind.name }));
    },
  });

  // the widgets as shown: the server's, at the places of a change that is still on its way
  const places = new Map((pending ?? []).map((place) => [place.id, place]));
  const widgets = (start?.widgets ?? []).flatMap((w) => {
    if (!pending) return [w];
    const place = places.get(w.id);
    return place ? [{ ...w, ...place }] : [];
  });
  const sizes = Object.fromEntries((start?.kinds ?? []).map((kind) => [kind.key, { min: kind.min, max: kind.max }]));
  const commit = (layout: Place[]) => {
    setPending(layout);
    sent.current += 1;
    store.mutate({ layout, number: sent.current });
  };
  const arranging: Arranging | null = editing
    ? {
        sizes,
        added,
        onPreview: setPending,
        onCommit: commit,
        onStep: (id: string, how: Step) => {
          const widget = widgets.find((w) => w.id === id);
          if (!widget) return;
          const next = stepped(widgets.map(placeOf), id, how, sizes[widget.type] ?? ANY);
          const place = next.find((w) => w.id === id) as Place;
          setStatus(t("placed", { name: widget.title, row: place.y + 1, column: place.x + 1, width: place.w }));
          commit(next);
        },
        onRemove: (id: string) => commit(without(widgets.map(placeOf), id)),
        onSettings: setConfiguring,
      }
    : null;

  return {
    open,
    toggle: () => setOpen((before) => !before),
    narrow,
    fixed,
    status,
    widgets,
    arranging,
    catalog: {
      open: catalog,
      show: () => setCatalog(true),
      hide: () => setCatalog(false),
      choose: (kind: KindOfWidget) => add.mutate(kind),
      busy: add.isPending,
    },
    compact: () => commit(compacted(widgets.map(placeOf))),
    phone: { order: (ids: string[]) => phone.mutate(ids), busy: phone.isPending },
    // a phone arranges nothing but the order; a widget's settings and removing it, it may (request, 2026-12-21
    onPhone: onPhone
      ? { onRemove: (id: string) => commit(without(widgets.map(placeOf), id)), onSettings: setConfiguring }
      : null,
    configuring: arranging || onPhone ? (widgets.find((w) => w.id === configuring) ?? null) : null,
    closeSettings: () => setConfiguring(null),
    failed: store.isError || add.isError || phone.isError,
  };
}

function setPhoneOrder(client: ReturnType<typeof useQueryClient>, ids: string[]) {
  const at = new Map(ids.map((id, n) => [id, n]));
  client.setQueryData<Start>(START_KEY, (before) =>
    before ? { ...before, widgets: before.widgets.map((w) => ({ ...w, phone: at.get(w.id) ?? w.phone })) } : before,
  );
}
