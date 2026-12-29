import { describe, expect, it } from "vitest";
import { categoryLabel, filterEntries, type LibraryEntry } from "./library";

const entries: LibraryEntry[] = [
  { id: "heart", name: "Heart", category: "stars-hearts", tags: ["heart", "love", "valentine"] },
  { id: "star-5", name: "Star, 5 points", category: "stars-hearts", tags: ["star", "classic"] },
  { id: "cat-head", name: "Cat", category: "animals", tags: ["cat", "pet", "kitten"] },
  { id: "christmas-tree", name: "Christmas tree", category: "seasonal", tags: ["christmas", "tree", "winter"] },
];

describe("categoryLabel", () => {
  it("writes a readable name", () => {
    expect(categoryLabel("stars-hearts")).toBe("Stars & hearts");
    expect(categoryLabel("animals")).toBe("Animals");
  });
});

describe("filterEntries", () => {
  it("returns everything for an empty search", () => expect(filterEntries(entries, "  ", null)).toHaveLength(4));
  it("finds by name, tag or id, ignoring case", () => {
    expect(filterEntries(entries, "KITTEN", null).map((e) => e.id)).toEqual(["cat-head"]);
    expect(filterEntries(entries, "love", null).map((e) => e.id)).toEqual(["heart"]);
    expect(filterEntries(entries, "star-5", null).map((e) => e.id)).toEqual(["star-5"]);
  });
  it("needs every word to match", () => {
    expect(filterEntries(entries, "christmas winter", null).map((e) => e.id)).toEqual(["christmas-tree"]);
    expect(filterEntries(entries, "christmas cat", null)).toEqual([]);
  });
  it("limits to a category and combines it with the search", () => {
    expect(filterEntries(entries, "", "stars-hearts").map((e) => e.id)).toEqual(["heart", "star-5"]);
    expect(filterEntries(entries, "star", "animals")).toEqual([]);
  });
  it("matches the category name too", () => expect(filterEntries(entries, "seasonal", null).map((e) => e.id)).toEqual(["christmas-tree"]));
});
