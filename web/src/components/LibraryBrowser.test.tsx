import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { Library } from "../library";
import { LibraryPicker } from "./LibraryBrowser";

const library: Library = {
  categories: ["animals", "stars-hearts"],
  entries: [
    { id: "heart", name: "Heart", category: "stars-hearts", tags: ["love"] },
    { id: "cat-head", name: "Cat", category: "animals", tags: ["pet"] },
  ],
};

const html = renderToStaticMarkup(
  <LibraryPicker label="Shape" hint="Pick one." library={library} value="cat-head" imageUrl={(id) => `/img/${id}.svg`} onChange={() => {}} />,
);

describe("LibraryPicker", () => {
  it("shows every shape as a picture button and marks the chosen one", () => {
    expect(html).toContain('src="/img/heart.svg"');
    expect(html).toContain('src="/img/cat-head.svg"');
    expect(html).toMatch(/aria-pressed="true"[^>]*title="Cat"/);
    expect(html).toMatch(/aria-pressed="false"[^>]*title="Heart"/);
  });
  it("names the chosen shape and offers a search and the categories", () => {
    expect(html).toContain("Search 2 shapes");
    expect(html).toContain(">Stars &amp; hearts<");
    expect(html).toContain(">All<");
    expect(html).toContain("Pick one.");
  });
});
