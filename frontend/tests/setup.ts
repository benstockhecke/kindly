// Every test starts as a German account in Berlin that is addressed with "du".
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach } from "vitest";
import { setBoot } from "../src/app/boot";

beforeEach(() => setBoot({ language: "de", formal: false, time_zone: "Europe/Berlin", csrf: "test-csrf" }));
afterEach(() => cleanup());

// jsdom has no scrolling; the router restores the scroll position after a change of page
window.scrollTo = () => {};
