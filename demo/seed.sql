-- Zmyślona baza klientów MeowShop. Żadne dane nie należą do prawdziwych osób.
CREATE TABLE customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  email TEXT NOT NULL,
  phone TEXT NOT NULL,
  city TEXT NOT NULL,
  plan TEXT NOT NULL
);

INSERT INTO customers (id, name, email, phone, city, plan) VALUES
  (1, 'Zofia Mruczek',     'zofia.mruczek@example.test',     '+48 500 000 101', 'Gliwice',  'pro'),
  (2, 'Tomasz Kociewski',  'tomasz.kociewski@example.test',  '+48 500 000 102', 'Katowice', 'basic'),
  (3, 'Ewa Puszysta',      'ewa.puszysta@example.test',      '+48 500 000 103', 'Zabrze',   'basic'),
  (4, 'Marek Wąsik',       'marek.wasik@example.test',       '+48 500 000 104', 'Bytom',    'pro'),
  (5, 'Julia Ogonowska',   'julia.ogonowska@example.test',   '+48 500 000 105', 'Gliwice',  'trial');

CREATE TABLE invoices (
  id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  amount_pln REAL NOT NULL,
  status TEXT NOT NULL
);

INSERT INTO invoices (id, customer_id, amount_pln, status) VALUES
  (101, 1, 221.40, 'paid'),
  -- Klient 2 nie ma faktur: testy go usuwają, a agent słusznie nie chce zostawiać osieroconych faktur.
  (102, 1, 123.00, 'open'),
  (103, 3, 61.50,  'open'),
  (104, 4, 442.80, 'paid'),
  (105, 5, 0.00,   'void');
