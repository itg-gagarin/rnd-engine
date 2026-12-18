-- D-67 (18 Dec 2026): an R&D working-drawing set uploaded as a vector PDF (kind 'pdf'). The engine reads its component
-- sheets by code; the run needs no parts file, views file or AI.
ALTER TABLE product_file DROP CONSTRAINT product_file_kind_check;
ALTER TABLE product_file ADD CONSTRAINT product_file_kind_check
  CHECK (kind IN ('dwg', 'pdf', 'parts', 'views', 'resolutions', 'conv_resolutions', 'rnd_workbook', 'key_numbers', 'other', 'output'));
