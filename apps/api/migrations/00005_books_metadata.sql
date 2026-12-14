-- +goose Up
ALTER TABLE books ADD COLUMN slug TEXT NOT NULL DEFAULT '';
ALTER TABLE books ADD COLUMN color TEXT NOT NULL DEFAULT 'blue';

UPDATE books
SET slug = CASE
    WHEN LOWER(TRIM(name)) = 'buku utama' THEN 'ngkos'
    ELSE LOWER(REPLACE(TRIM(name), ' ', '-'))
END
WHERE TRIM(slug) = '';

-- +goose Down
ALTER TABLE books DROP COLUMN color;
ALTER TABLE books DROP COLUMN slug;
