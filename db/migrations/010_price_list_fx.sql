-- S2 (owner, 16 Dec 2026): a price list and an exchange rate are uploaded on the Master data page.
--   price_list: the upload, turned into the engine's price book (engine/standards/price_books/master.json)
--   fx:         one IDR per USD rate for a month (engine/standards/pricing_fx.json)
ALTER TABLE standard_file DROP CONSTRAINT standard_file_kind_check;
ALTER TABLE standard_file ADD CONSTRAINT standard_file_kind_check
  CHECK (kind IN ('house_rules', 'buyer_table', 'price_book', 'rulebook', 'known_product', 'reference', 'supplier', 'price_list', 'fx'));
