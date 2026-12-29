import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EntryChooser } from "./EntryChooser";

const groups = [
  {
    label: "Häufig",
    choices: [
      { value: "body", label: "Gewicht und Körperfett" },
      { value: "pressure", label: "Blutdruck" },
    ],
  },
  { label: "Bewegung", choices: [{ value: "loinc:41950-7", label: "Schritte" }] },
  { label: "Schlaf", choices: [{ value: "loinc:93832-4", label: "Schlafdauer" }] },
];

describe("the quick entry's choice", () => {
  it("shows the frequent ones, folds the areas, and finds a value by its name", () => {
    const chosen = vi.fn();
    render(<EntryChooser groups={groups} value="body" onChange={chosen} />);
    expect((screen.getByRole("radio", { name: "Gewicht und Körperfett" }) as HTMLInputElement).checked).toBe(true);
    expect(screen.getByText("Bewegung").closest("details")?.open).toBe(false); // folded
    fireEvent.change(screen.getByPlaceholderText("Weitere Werte suchen"), { target: { value: "schritt" } });
    expect(screen.queryByRole("radio", { name: "Blutdruck" })).toBeNull();
    fireEvent.click(screen.getByRole("radio", { name: "Schritte" }));
    expect(chosen).toHaveBeenCalledWith("loinc:41950-7");
    fireEvent.change(screen.getByPlaceholderText("Weitere Werte suchen"), { target: { value: "xyz" } });
    expect(screen.getByText("Nichts gefunden.")).toBeTruthy();
  });
});
