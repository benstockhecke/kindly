import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ChatText } from "./ChatText";

describe("the assistant's text in the chat widget", () => {
  it("makes paragraphs, lists and bold text, never HTML", () => {
    const { container } = render(
      <ChatText text={"Ein Rat.\nZweite Zeile.\n\n- **Husten:** warmer Tee\n- Ruhe\n\n<b>nicht fett</b>"} />,
    );
    expect(container.querySelectorAll("p")).toHaveLength(2);
    expect(container.querySelector("p br")).not.toBeNull();
    expect([...container.querySelectorAll("li")].map((li) => li.textContent)).toEqual(["Husten: warmer Tee", "Ruhe"]);
    expect(container.querySelector("li strong")?.textContent).toBe("Husten:");
    expect(container.querySelector("b")).toBeNull();
    expect(container.textContent).toContain("<b>nicht fett</b>");
  });
});
