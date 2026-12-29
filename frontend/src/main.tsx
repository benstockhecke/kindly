// The app's entry (ADR-0162): mounts into #app of the shell Django renders (templates/app/shell.html), or of the
// shell the service worker shows without a network (templates/app/offline_app.html, ADR-0163).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { boot } from "./app/boot";
import { start } from "./app/offline/bridge";
import { buildRouter } from "./app/router";
import { registerServiceWorker } from "./app/serviceWorker";
import { OfflineApp } from "./features/offline/OfflineApp";
import { OutboxBar } from "./features/offline/OutboxBar";

const holder = document.getElementById("app");
if (holder) {
  holder.removeAttribute("aria-busy");
  if (boot().offline) {
    // without a network: nothing is asked for, everything comes from the sealed copy once unlocked
    const queries = new QueryClient({
      defaultOptions: {
        queries: {
          retry: false,
          staleTime: Number.POSITIVE_INFINITY,
          networkMode: "always",
          refetchOnWindowFocus: false,
        },
      },
    });
    // after an entry, pages ask for their data again: offline the copy (with the entry shown) is what there is
    const invalidate = queries.invalidateQueries.bind(queries);
    queries.invalidateQueries = (filters, options) => invalidate({ ...filters, refetchType: "none" }, options);
    createRoot(holder).render(
      <StrictMode>
        <OfflineApp client={queries} router={buildRouter()} />
      </StrictMode>,
    );
  } else {
    const queries = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } });
    createRoot(holder).render(
      <StrictMode>
        <QueryClientProvider client={queries}>
          <OutboxBar />
          <RouterProvider router={buildRouter()} />
        </QueryClientProvider>
      </StrictMode>,
    );
    void start(queries).catch(() => undefined);
    registerServiceWorker();
  }
}
