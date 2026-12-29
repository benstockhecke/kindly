import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { PhoneOrder } from "./PhoneOrder";

describe("the order on a phone (request, 2026-12-18", () => {
  const widgets = [
    { id: "w1", title: "Heute", phone: 1 },
    { id: "w2", title: "Diagramm", phone: 0 },
    { id: "w3", title: "Kalender", phone: 2 },
  ];
  it("lists the widgets as on a phone and moves one up or down", () => {
    const onOrder = vi.fn();
    render(<PhoneOrder widgets={widgets} open busy={false} onOrder={onOrder} />);
    const list = screen.getByRole("list");
    expect(
      within(list)
        .getAllByRole("listitem")
        .map((li) => li.textContent?.replace(/[↑↓]/g, "")),
    ).toEqual(["Diagramm", "Heute", "Kalender"]);
    expect((screen.getByRole("button", { name: "Diagramm nach oben" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Heute nach oben" }));
    expect(onOrder).toHaveBeenLastCalledWith(["w1", "w2", "w3"]);
    fireEvent.click(screen.getByRole("button", { name: "Heute nach unten" }));
    expect(onOrder).toHaveBeenLastCalledWith(["w2", "w3", "w1"]);
  });
});
