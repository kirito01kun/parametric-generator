// The shape library of a generator (cookie cutters): entries, search and category helpers. Pure functions, no React.

export type LibraryEntry = { id: string; name: string; category: string; tags: string[] };
export type Library = { entries: LibraryEntry[]; categories: string[] };

/** 'stars-hearts' -> 'Stars & hearts' */
export function categoryLabel(category: string): string {
  const text = category.replace(/-/g, " & ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** Entries whose name, id, category or tags contain every word of `query` (case does not matter), limited to one category if given. */
export function filterEntries(entries: LibraryEntry[], query: string, category: string | null): LibraryEntry[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((entry) => {
    if (category !== null && entry.category !== category) return false;
    const haystack = [entry.name, entry.id, entry.category.replace(/-/g, " "), ...entry.tags].join(" ").toLowerCase();
    return words.every((word) => haystack.includes(word));
  });
}
