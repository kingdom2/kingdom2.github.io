-- مسودة تصميم فقط (غير منفَّذة). Postgres / Supabase.
create table customers (
  id uuid primary key, owner_id uuid not null default auth.uid(),
  name text not null, code text, phone text, sector text, district text, address text,
  lat double precision, lng double precision, class text, status text, freq int,
  grp text, ord int, notes text, custom jsonb default '{}', source text,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), deleted_at timestamptz
);
create table visits (
  id uuid primary key, owner_id uuid not null default auth.uid(),
  customer_id uuid not null references customers(id),
  at timestamptz not null, date date not null, outcome text not null,
  done boolean not null, sale boolean not null, follow boolean not null,
  notes text, next_date date, follow_date date, unplanned boolean default false, plan_id text,
  cancelled boolean default false, cancel_reason text, history jsonb default '[]',
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table tasks (
  id uuid primary key, owner_id uuid not null default auth.uid(),
  customer_id uuid not null references customers(id), visit_id uuid references visits(id),
  title text, due date, status text not null, result text, done_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table plans (
  id uuid primary key, owner_id uuid not null default auth.uid(),
  date date not null, cap int, items jsonb not null default '[]',
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
  unique (owner_id, date)
);
create table orders (  -- المرحلة 4 (timeline و items مخزَّنان كـ jsonb ويُحتفظ بهما كاملين)
  id uuid primary key, owner_id uuid not null default auth.uid(),
  no text not null, customer_id uuid not null references customers(id), visit_id uuid references visits(id),
  date date not null, created_at timestamptz not null, items jsonb not null, discount numeric default 0, total numeric not null,
  notes text, expected_date date, status text not null, stalled boolean default false, stalled_reason text,
  carrier text, tracking text, ship_date date, expected_arrival date, delivered_at timestamptz,
  timeline jsonb not null default '[]', updated_at timestamptz not null default now(),
  unique (owner_id, no)
);
create unique index orders_one_live_per_visit on orders (owner_id, visit_id) where visit_id is not null and status <> 'cancelled';
alter table tasks add column order_id uuid references orders(id), add column key text;
create table settings (owner_id uuid not null default auth.uid(), key text not null, value jsonb, updated_at timestamptz default now(), primary key (owner_id, key));
create table custom_fields (id uuid primary key, owner_id uuid not null default auth.uid(), entity text, label text, type text, options jsonb, updated_at timestamptz default now());
create table audit_log (id uuid primary key, owner_id uuid not null default auth.uid(), at timestamptz, action text, store text, rid text, note text);
create index on visits (owner_id, customer_id, date);
create index on customers (owner_id, updated_at);
-- ===== المرحلة 2 (تصميم فقط، غير منفَّذ) =====
alter table customers add column manager text, add column phone2 text, add column email text, add column city text, add column biz_type text,
  add column priority text check (priority in ('high','med','low')), add column first_deal_date date, add column class_lock boolean default false;
create table contacts (id uuid primary key, owner_id uuid not null default auth.uid(), customer_id uuid not null references customers(id) on delete cascade,
  name text not null, role text, phone text, email text, "primary" boolean default false, notes text,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), deleted_at timestamptz);
create table activities (id uuid primary key, owner_id uuid not null default auth.uid(), customer_id uuid not null references customers(id) on delete cascade,
  kind text not null check (kind in ('call','whatsapp','email','meeting','note')), note text not null, at timestamptz not null,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), deleted_at timestamptz);
create table reminders (id uuid primary key, owner_id uuid not null default auth.uid(), customer_id uuid not null references customers(id) on delete cascade,
  visit_id uuid references visits(id), order_id uuid references orders(id), title text not null, due date not null,
  status text not null default 'open' check (status in ('open','done','cancelled')), result text, done_at timestamptz,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), deleted_at timestamptz);
create table products (id uuid primary key, owner_id uuid not null default auth.uid(), name text not null, name_key text not null,
  sku text, unit text, category text, price numeric check (price >= 0), active boolean default true,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now(), deleted_at timestamptz,
  unique (owner_id, name_key));
create table saved_filters (id uuid primary key, owner_id uuid not null default auth.uid(), name text not null, scope text default 'customers',
  criteria jsonb not null default '{}', created_at timestamptz not null default now(), updated_at timestamptz not null default now(), unique (owner_id, name));
create index on contacts (owner_id, customer_id); create index on activities (owner_id, customer_id, at);
create index on reminders (owner_id, customer_id, due); create index on orders (owner_id, customer_id, date);
-- نفس سياسة RLS لمستخدم واحد على كل الجداول الجديدة
do $$ declare t text; begin foreach t in array array['contacts','activities','reminders','products','saved_filters'] loop
  execute format('alter table %I enable row level security', t);
  execute format('create policy own_rows on %I for all using (owner_id = auth.uid()) with check (owner_id = auth.uid())', t); end loop; end $$;
-- أمان: RLS لكل جدول (مثال)
alter table customers enable row level security;
create policy own_rows on customers for all using (owner_id = auth.uid()) with check (owner_id = auth.uid());
-- كرّر السياسة لبقية الجداول. لا تستخدم مفتاح service_role في الواجهة.
