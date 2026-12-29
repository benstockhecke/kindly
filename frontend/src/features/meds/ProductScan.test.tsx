import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProductScan } from "./ProductScan";

const FOUND = {
  lines: [] as string[],
  uid: "3f0c0000-0000-0000-0000-000000000000",
  status: "found",
  pzn: "01234567",
  name: "Synthetamol",
  strength: "50 mg",
  form: "tablet",
  active: "Synthetamolum",
  sources: [{ url: "https://example.org/shop", title: "Shop" }],
};

describe("the package's barcode", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("offers only the photo where the browser cannot read barcodes, and sends it to be read", async () => {
    const sent: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        sent.push(request.url);
        const body = request.url.includes("/package")
          ? { ...FOUND, status: "pending", pzn: "" }
          : { ...FOUND, pzn: "", lines: ["Synthetamol", "Filmtabletten"] };
        return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
      }),
    );
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const photo = vi.fn();
    const name = vi.fn();
    render(<ProductScan onFound={() => {}} onPhoto={photo} onName={name} />);
    expect(screen.queryByLabelText("Barcode scannen")).toBeNull();
    const file = new File(["x"], "front.jpg", { type: "image/jpeg" });
    fireEvent.change(screen.getByLabelText("Packung fotografieren"), { target: { files: [file] } });
    await waitFor(() => expect(photo).toHaveBeenCalledWith(file));
    await vi.advanceTimersByTimeAsync(2500);
    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("Von der Packung eingetragen"));
    expect(sent[0]).toContain("/api/v1/meds/package");
    fireEvent.click(screen.getByRole("button", { name: "Filmtabletten" }));
    expect(name).toHaveBeenCalledWith("Filmtabletten");
    vi.useRealTimers();
  });

  it("reads the code in the browser, sends only it, and fills the form", async () => {
    const sent: unknown[] = [];
    vi.stubGlobal(
      "BarcodeDetector",
      class {
        detect = async () => [{ rawValue: "-01234567" }];
      },
    );
    vi.stubGlobal("createImageBitmap", async () => ({}));
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        sent.push(await request.clone().json());
        return new Response(JSON.stringify(FOUND), { headers: { "Content-Type": "application/json" } });
      }),
    );
    const found = vi.fn();
    render(<ProductScan onFound={found} onPhoto={() => {}} onName={() => {}} />);
    const file = new File(["x"], "package.jpg", { type: "image/jpeg" });
    fireEvent.change(screen.getByLabelText("Barcode scannen"), { target: { files: [file] } });
    await waitFor(() => expect(found).toHaveBeenCalled());
    expect(sent).toEqual([{ code: "-01234567" }]);
    expect(found.mock.calls[0]?.[0]).toMatchObject({ name: "Synthetamol", strength: "50 mg", form: "tablet" });
    expect(screen.getByRole("status").textContent).toContain("Aus PZN 01234567 eingetragen");
  });

  it("says so when the photo has no barcode", async () => {
    vi.stubGlobal(
      "BarcodeDetector",
      class {
        detect = async () => [];
      },
    );
    vi.stubGlobal("createImageBitmap", async () => ({}));
    render(<ProductScan onFound={() => {}} onPhoto={() => {}} onName={() => {}} />);
    fireEvent.change(screen.getByLabelText("Barcode scannen"), {
      target: { files: [new File(["x"], "p.jpg", { type: "image/jpeg" })] },
    });
    expect(await screen.findByText(/kein Barcode zu erkennen/)).toBeTruthy();
  });
});
