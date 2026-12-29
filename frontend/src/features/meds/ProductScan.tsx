// A medication from its package instead of typing (ADR-0174, request, 2026-12-13, two ways:
// - the barcode: the browser reads it itself (BarcodeDetector: Chrome on Android and others; not Safari, there the
//   button is not shown), only the code goes to kindly, the worker looks the PZN up with a plain web search;
// - a photo of the front: kindly reads it on its own server (Tesseract) and searches the name and strength it read.
// The form is filled in; with a photo, the lines read can be tapped as the name, and the photo becomes the
// package's photo when the form is saved.
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { lookUpBarcode, lookUpPackage, type Product, productResult } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const ASK_EVERY = 2000; // ms
const ASK_AT_MOST = 45; // a minute and a half: reading a photo takes a while

interface Detected {
  rawValue: string;
}
interface Detector {
  detect(image: ImageBitmap): Promise<Detected[]>;
}
type DetectorClass = new (options: { formats: string[] }) => Detector;

/** The browser's own barcode reader, or null where there is none. */
function detector(): Detector | null {
  const found = (globalThis as { BarcodeDetector?: DetectorClass }).BarcodeDetector;
  return found ? new found({ formats: ["code_39", "data_matrix", "ean_13"] }) : null;
}

export type Found = Pick<Product, "name" | "strength" | "form" | "active">;
type State =
  | "idle"
  | "reading"
  | "searching"
  | "photo"
  | "found"
  | "none"
  | "nocode"
  | "unavailable"
  | "refused"
  | "failed";

async function waitFor(uid: string): Promise<Product> {
  for (let n = 0; n < ASK_AT_MOST; n++) {
    await new Promise((done) => setTimeout(done, ASK_EVERY));
    const found = await productResult(uid);
    if (found.status !== "pending") return found;
  }
  throw new Error("too long");
}

export function ProductScan({
  onFound,
  onPhoto,
  onName,
}: {
  onFound: (product: Found) => void;
  onPhoto: (file: File) => void; // the photo of the front, for the package's photo
  onName: (name: string) => void; // a line read, tapped as the name
}) {
  const id = useId();
  const [state, setState] = useState<State>("idle");
  const [result, setResult] = useState<Product | null>(null);
  const barcodes = detector() !== null;

  async function finish(started: Product) {
    const found = started.status === "pending" && started.uid ? await waitFor(started.uid) : started;
    setResult(found);
    if (found.status === "found") onFound(found);
    setState(found.status as State);
  }

  async function barcode(file: File) {
    setState("reading");
    setResult(null);
    try {
      const codes = await detector()?.detect(await createImageBitmap(file));
      const code = codes?.[0]?.rawValue;
      if (!code) return setState("nocode");
      const started = await lookUpBarcode(code);
      if (started.uid === null) return setState(started.status === "none" ? "nocode" : (started.status as State));
      setResult(started);
      setState("searching");
      await finish(started);
    } catch {
      setState("failed");
    }
  }

  async function photo(file: File) {
    setState("photo");
    setResult(null);
    try {
      const started = await lookUpPackage(file);
      if (started.uid !== null) onPhoto(file);
      await finish(started);
    } catch {
      setState("failed");
    }
  }

  const pzn = { pzn: result?.pzn ?? "" };
  const picker = (key: string, label: string, run: (file: File) => Promise<void>) => (
    <>
      <label htmlFor={`${id}-${key}`} className="button-secondary button-small">
        {label}
      </label>
      <input
        type="file"
        id={`${id}-${key}`}
        className="visually-hidden"
        accept="image/*"
        capture="environment"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) void run(file);
        }}
      />{" "}
    </>
  );
  const lines = state === "found" || state === "none" ? (result?.lines ?? []) : [];
  return (
    <div className="product-scan">
      <p>
        {barcodes && picker("code", t("scanBarcode"), barcode)}
        {picker("photo", t("scanPhoto"), photo)}
      </p>
      <p className="muted small" role="status">
        {state === "idle" && t(barcodes ? "scanHint" : "scanPhotoHint", { brand: boot().brand })}
        {state === "reading" && t("scanReading")}
        {state === "searching" && t("scanSearching", pzn)}
        {state === "photo" && t("scanPhotoReading", { brand: boot().brand })}
        {state === "found" && (result?.pzn ? t("scanFound", pzn) : t("scanPhotoFound"))}
        {state === "none" && (result?.pzn ? t("scanNone", pzn) : t("scanPhotoNone"))}
        {state === "nocode" && t("scanNoCode")}
        {state === "unavailable" && t("scanUnavailable")}
        {state === "refused" && t("scanRefused")}
        {state === "failed" && t("scanFailed")}
        {state === "found" &&
          result?.sources.map((source) => (
            <span key={source.url}>
              {" · "}
              <a href={source.url} target="_blank" rel="noopener noreferrer">
                {source.title}
              </a>
            </span>
          ))}
      </p>
      {lines.length > 0 && (
        <p className="small">
          {t("scanOtherName")}{" "}
          {lines.slice(0, 6).map((line) => (
            <button key={line} type="button" className="chip" onClick={() => onName(line)}>
              {line}
            </button>
          ))}
        </p>
      )}
    </div>
  );
}
