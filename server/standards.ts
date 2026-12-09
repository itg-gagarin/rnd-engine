// The buyer tables and price books a product may point to. They are files in engine/standards/ (git is the master
// copy, D-13). This list is kept in step with that folder by a test (tests/api/products.test.ts).
export const BUYER_TABLES = ['buyer_BJS.json', 'collection_AW_LaurelHills.json'] as const;
export const PRICE_BOOKS = ['price_books/april_2025.json', 'price_books/april_2025_bjs.json'] as const;

// Buyer detected from a drawing's file name (Costing studio): the buyer's short name at a word boundary picks its table
// and price book. Only buyers that have a table are listed; anything else runs without a buyer table (Tier 2 rules flag).
export const BUYER_HINTS: { match: RegExp; buyer: string; buyer_table: (typeof BUYER_TABLES)[number]; price_book: (typeof PRICE_BOOKS)[number] | null }[] = [
  { match: /(^|[^a-z])bjs([^a-z]|$)|twigs road/i, buyer: 'BJS', buyer_table: 'buyer_BJS.json', price_book: 'price_books/april_2025_bjs.json' },
  { match: /(^|[^a-z])aw([^a-z]|$)|laurel hills/i, buyer: 'AW', buyer_table: 'collection_AW_LaurelHills.json', price_book: null },
];

export function buyerFromName(name: string) {
  return BUYER_HINTS.find((h) => h.match.test(name)) || null;
}
