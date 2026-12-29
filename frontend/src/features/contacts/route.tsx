// The address of the address book: /contacts/ (contacts/views.py: index hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { ContactsPage } from "./ContactsPage";

export function contactsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/contacts/", component: ContactsPage });
}
