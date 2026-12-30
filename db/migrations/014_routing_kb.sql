-- D-80 (30 Dec 2026): the routing knowledge base (routing_kb.json, learned from the factory's SAP routings) is uploaded on the
-- Standards page like the other engine files; the worker writes the newest upload into engine/standards before each run.
ALTER TABLE standard_file DROP CONSTRAINT standard_file_kind_check;
ALTER TABLE standard_file ADD CONSTRAINT standard_file_kind_check
  CHECK (kind IN ('house_rules', 'buyer_table', 'price_book', 'rulebook', 'known_product', 'reference', 'supplier', 'price_list', 'fx', 'settings', 'routing_kb'));
