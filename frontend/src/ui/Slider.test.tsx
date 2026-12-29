import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { Slider } from "./Slider";

const scale = {
  key: "mood",
  text: "Stimmung",
  low: "sehr schlecht",
  high: "sehr gut",
  examples: { "70": "meist heiter" },
};

function Held() {
  const [value, setValue] = useState<number | null>(null);
  return <Slider id="s" scale={scale} value={value} onChange={setValue} />;
}

describe("a slider held by a finger (request, 2026-12-21", () => {
  it("shows the value above the thumb while it is held, and only then", () => {
    const { container } = render(<Held />);
    const input = screen.getByLabelText("Stimmung");
    expect(container.querySelector(".scale-bubble")).toBeNull();
    fireEvent.pointerDown(input);
    fireEvent.change(input, { target: { value: "70" } });
    // on the page itself, so no widget cuts it off (request, 2026-12-21
    expect(container.querySelector(".scale-bubble")).toBeNull();
    const bubble = document.body.querySelector(".scale-bubble") as HTMLElement;
    expect(bubble.parentElement).toBe(document.body);
    expect(bubble.textContent).toBe("70meist heiter");
    expect(bubble.style.getPropertyValue("--at")).toBe("0.7");
    act(() => {
      window.dispatchEvent(new Event("touchend"));
    });
    expect(document.body.querySelector(".scale-bubble")).toBeNull();
  });

  it("stays while the browser hands the drag to the slider (a cancelled pointer)", () => {
    render(<Held />);
    fireEvent.pointerDown(screen.getByLabelText("Stimmung"));
    act(() => {
      window.dispatchEvent(new Event("pointercancel"));
    });
    fireEvent.change(screen.getByLabelText("Stimmung"), { target: { value: "40" } });
    expect(document.body.querySelector(".scale-bubble")).toBeTruthy();
  });
});
