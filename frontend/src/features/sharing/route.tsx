// The addresses of sharing: the person's shares, a new one ("?role=<relation>", "&usual=1" ticks what is usual,
// "&contact=<id>" shares with a contact of the address book), the link shown once, changing a share and deciding on
// a request for a focus. sharing/views.py hands them to the app's shell (one frame); the pages that change who
// sees what ask for a fresh sign-in there.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import type { NewQuery } from "./api";
import { TalkPage, TalksPage } from "./Messages";
import { NewSharePage } from "./NewSharePage";
import { EditPage, LinkPage, RequestPage } from "./Pages";
import { SharesPage } from "./SharesPage";

// numbers, so that the address reads "?role=doctor&usual=1&contact=7" (a text "1" would be written in quotes)
type NewSearch = { role?: string; usual?: number; contact?: number };

/** The address of a new share as the page reads it. */
export function readNew(search: Record<string, unknown>): NewSearch {
  const role = typeof search.role === "string" ? search.role : "";
  const usual =
    search.usual !== undefined &&
    search.usual !== "" &&
    search.usual !== 0 &&
    search.usual !== "0" &&
    search.usual !== false;
  const contact = Number(search.contact);
  return {
    ...(role ? { role } : {}),
    ...(usual ? { usual: 1 } : {}),
    ...(Number.isInteger(contact) && contact > 0 ? { contact } : {}),
  };
}

export function sharingRoutes(parent: AnyRoute) {
  const fresh = createRoute({
    getParentRoute: () => parent,
    path: "/sharing/new/",
    validateSearch: readNew,
    component: function NewShareRoute() {
      const search = fresh.useSearch();
      const asked: NewQuery = {
        role: search.role ?? "",
        usual: Boolean(search.usual),
        contact: search.contact ? String(search.contact) : "",
      };
      return <NewSharePage asked={asked} />;
    },
  });
  const edit = createRoute({
    getParentRoute: () => parent,
    path: "/sharing/$pk/edit/",
    component: function EditRoute() {
      return <EditPage pk={Number(edit.useParams().pk)} />;
    },
  });
  const asked = createRoute({
    getParentRoute: () => parent,
    path: "/sharing/$pk/request/",
    component: function RequestRoute() {
      return <RequestPage pk={Number(asked.useParams().pk)} />;
    },
  });
  return [
    createRoute({ getParentRoute: () => parent, path: "/sharing/", component: SharesPage }),
    fresh,
    createRoute({ getParentRoute: () => parent, path: "/sharing/new/link/", component: LinkPage }),
    edit,
    asked,
  ];
}

/** The person's messages with the professionals they share with: the conversations and one of them (a frame of its own). */
export function messageRoutes(parent: AnyRoute) {
  const talk = createRoute({
    getParentRoute: () => parent,
    path: "/sharing/messages/$pk/",
    component: function TalkRoute() {
      return <TalkPage pk={Number(talk.useParams().pk)} />;
    },
  });
  return [createRoute({ getParentRoute: () => parent, path: "/sharing/messages/", component: TalksPage }), talk];
}
