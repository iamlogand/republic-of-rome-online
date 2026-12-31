/**
 * Converts a string to its possessive form by adding 's or ' depending on the last letter.
 */
export function toPossessive(str: string): string {
  if (!str || str.length === 0) {
    return str
  }
  if (str.toLowerCase().endsWith("s")) {
    return str + "'"
  }
  return str + "'s"
}

/**
 * Format a list of strings with commas and 'and' before the last item.
 */
export function formatList(items: string[]): string {
  if (items.length === 0) return ""
  if (items.length === 1) return items[0]
  if (items.length === 2) return `${items[0]} and ${items[1]}`
  return `${items.slice(0, -1).join(", ")}, and ${items[items.length - 1]}`
}

/**
 * Capitalize the first letter.
 */
export function toSentenceCase(str: string): string {
  if (!str || str.length === 0) {
    return str
  }
  return str.charAt(0).toUpperCase() + str.slice(1)
}

const TITLE_CASE_SMALL_WORDS = new Set([
  "a",
  "an",
  "and",
  "at",
  "for",
  "of",
  "the",
  "to",
])

/**
 * Capitalize the first letter of every word except short connecting words.
 */
export function toTitleCase(str: string): string {
  return str
    .split(" ")
    .map((word, i) =>
      i > 0 && TITLE_CASE_SMALL_WORDS.has(word) ? word : toSentenceCase(word),
    )
    .join(" ")
}

/**
 * Formats a count with its noun, pluralizing the noun when the count is not 1.
 */
export function pluralize(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? "" : "s"}`
}

/**
 * Converts a Roman family name to its adjectival form.
 */
export function toFamilyAdjective(familyName: string): string {
  if (familyName.endsWith("us")) {
    return familyName.slice(0, -2) + "an"
  }
  return familyName
}
