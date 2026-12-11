INSERT OR IGNORE INTO accounts (name, type, initial_balance) VALUES
    ('Tunai', 'cash', 0),
    ('Rekening Utama', 'bank', 0),
    ('E-Wallet', 'ewallet', 0);

INSERT OR IGNORE INTO categories (name, type) VALUES
    ('Bayar Kos', 'expense'),
    ('Makan & Minum', 'expense'),
    ('Listrik & Air', 'expense'),
    ('Internet & Pulsa', 'expense'),
    ('Laundry', 'expense'),
    ('Transportasi', 'expense'),
    ('Kebutuhan Harian', 'expense'),
    ('Jajan & Nongkrong', 'expense'),
    ('Lain-lain', 'expense'),
    ('Kiriman Orang Tua', 'income'),
    ('Gaji / Freelance', 'income'),
    ('Beasiswa', 'income'),
    ('Lain-lain', 'income');
