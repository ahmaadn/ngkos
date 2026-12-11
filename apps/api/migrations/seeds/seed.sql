INSERT OR IGNORE INTO users (id, name, email, password_hash, is_active) VALUES
    (1, 'Default User', 'default@ngkos.local', '$disabled$default-user-no-login', 1);

INSERT OR IGNORE INTO books (id, user_id, name, description) VALUES
    (1, 1, 'Buku Utama', 'Buku kas default');

INSERT OR IGNORE INTO accounts (book_id, name, type, initial_balance) VALUES
    (1, 'Tunai', 'cash', 0),
    (1, 'Rekening Utama', 'bank', 0),
    (1, 'E-Wallet', 'ewallet', 0);

INSERT OR IGNORE INTO categories (book_id, name, type) VALUES
    (1, 'Bayar Kos', 'expense'),
    (1, 'Makan & Minum', 'expense'),
    (1, 'Listrik & Air', 'expense'),
    (1, 'Internet & Pulsa', 'expense'),
    (1, 'Laundry', 'expense'),
    (1, 'Transportasi', 'expense'),
    (1, 'Kebutuhan Harian', 'expense'),
    (1, 'Jajan & Nongkrong', 'expense'),
    (1, 'Lain-lain', 'expense'),
    (1, 'Kiriman Orang Tua', 'income'),
    (1, 'Gaji / Freelance', 'income'),
    (1, 'Beasiswa', 'income'),
    (1, 'Lain-lain', 'income');

INSERT OR IGNORE INTO plan_groups (book_id, name, description, sort_order) VALUES
    (1, 'Umum', 'Rencana pembelian umum', 0);
