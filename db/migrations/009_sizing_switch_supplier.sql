-- Owner's requests of 10 Dec 2026:
--  * a switch per product: cost with R&D's sizing rules (default) or with the sizes as read from the drawing only;
--  * supplier master data (uploaded on the Standards page) and the product's supplier, chosen from it or none.
--    Codes come from ITG's master data (CLAUDE.md section 6): the platform never invents a supplier code.
ALTER TABLE product ADD COLUMN rnd_sizing boolean NOT NULL DEFAULT true;
ALTER TABLE product ADD COLUMN supplier text;
ALTER TABLE standard_file DROP CONSTRAINT standard_file_kind_check;
ALTER TABLE standard_file ADD CONSTRAINT standard_file_kind_check
  CHECK (kind IN ('house_rules', 'buyer_table', 'price_book', 'rulebook', 'known_product', 'reference', 'supplier'));
