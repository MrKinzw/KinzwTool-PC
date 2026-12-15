CREATE TABLE plans (id TEXT PRIMARY KEY, name TEXT NOT NULL, days INTEGER NOT NULL, price TEXT NOT NULL);
INSERT INTO plans VALUES ('trial','تجربة 3 أيام',3,'مجاناً'), ('month','شهر',30,'حدد السعر'),
  ('year','سنة',365,'حدد السعر'), ('life','مدى الحياة',0,'حدد السعر');
CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, chosen TEXT REFERENCES plans(id), tiktok TEXT, shot TEXT, trial_used INTEGER NOT NULL DEFAULT 0);
CREATE TABLE licenses (key TEXT PRIMARY KEY, days INTEGER NOT NULL, user_id INTEGER, device TEXT,
  expires_at INTEGER, active INTEGER NOT NULL DEFAULT 1, reminded INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, plan TEXT NOT NULL,
  price TEXT NOT NULL, receipt TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', created_at INTEGER NOT NULL);
CREATE UNIQUE INDEX one_pending ON orders(user_id) WHERE status = 'pending';
CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
