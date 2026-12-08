// The buyer tables and price books a product may point to. They are files in engine/standards/ (git is the master
// copy, D-13). This list is kept in step with that folder by a test (tests/api/products.test.ts).
export const BUYER_TABLES = ['buyer_BJS.json', 'collection_AW_LaurelHills.json'] as const;
export const PRICE_BOOKS = ['price_books/april_2025.json', 'price_books/april_2025_bjs.json'] as const;
