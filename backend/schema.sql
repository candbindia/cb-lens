-- Kept out of the "public" schema so Supabase's REST API never exposes it. RLS is on as a second lock.
create schema if not exists cbci;
create sequence if not exists cbci.change_seq;
create table if not exists cbci.company(
  id serial primary key, cin text unique not null, name text not null, inc date,
  entity_type text, class text, status text, district text, city text, pin text, address text, emails text,
  listed text, sectors text[] not null default '{}', subsectors text[] not null default '{}',
  auth_cap float8, cap float8, revenue float8, profit float8, ebitda float8, fin_date date,
  employees float8, active_loans float8, loans float8, rating text, nic text, auditors text, website text, tracxn_url text,
  custom jsonb not null default '{}', overrides text[] not null default '{}',
  version bigint not null default 0, updated_at timestamptz not null default now());
create index if not exists company_version on cbci.company(version);
create index if not exists company_subs on cbci.company using gin(subsectors);
create index if not exists company_sectors on cbci.company using gin(sectors);
create table if not exists cbci.codissia(
  id serial primary key, key text unique not null, company_id int references cbci.company(id), name text not null,
  sector text, auditor text, auditor_firm text, address text, promoter_holding float8, shareholders float8,
  fin jsonb not null default '{}', entered boolean not null default false, edited boolean not null default false,
  contacts jsonb not null default '[]', version bigint not null default 0);
create table if not exists cbci.custom_column(
  id serial primary key, key text unique not null, label text not null, type text not null,
  options jsonb not null default '[]', created_by text, deleted boolean not null default false);
create table if not exists cbci.history(
  id serial primary key, company_id int, codissia_id int, field text not null, old jsonb, new jsonb,
  user_email text not null, at timestamptz not null default now());
create index if not exists history_company on cbci.history(company_id);
create table if not exists cbci.app_user(
  email text primary key, name text, role text not null default 'member' check (role in ('admin','member')),
  can_export boolean not null default false, active boolean not null default true, password_hash text);
create table if not exists cbci.saved_view(
  id serial primary key, owner text not null, name text not null, shared boolean not null default false, state jsonb not null);
create table if not exists cbci.conflict(
  id serial primary key, company_id int not null references cbci.company(id), field text not null,
  team_value jsonb, file_value jsonb, at timestamptz not null default now(), unique(company_id, field));
create table if not exists cbci.setting(key text primary key, value jsonb not null);
-- added for the funding and IPO listing files; "if not exists" upgrades a database made earlier
alter table cbci.company add column if not exists equity float8;
alter table cbci.company add column if not exists source text not null default 'master';
-- reference data: replaced as a whole on every upload
create table if not exists cbci.ipo_listing(
  id serial primary key, board text not null, company_id int references cbci.company(id), name text not null, listed_on date,
  location text, state text, sector text, subsector text, industry text, issue_size_cr float8, pe float8, exchange text, merchant_banker text);
create table if not exists cbci.funded_company(
  id serial primary key, company_id int references cbci.company(id), name text not null, legal_name text, cin text, city text,
  founded int, stage text, sector text, description text, founders text, equity_cr float8, valuation_cr float8, revenue_cr float8,
  revenue_on date, ebitda_cr float8, profit_cr float8, employees float8, score float8, email text, phone text, website text, tracxn_url text);
create table if not exists cbci.funding_round(
  id serial primary key, company_id int references cbci.company(id), company text not null, on_date date, round text, equity boolean not null,
  amount_cr float8, amount_usd_mn float8, city text, sector text, investors text, pre_money_cr float8, post_money_cr float8,
  revenue_multiple float8, facilitators text, source_link text);
create table if not exists cbci.investment(
  id serial primary key, investor text not null, type text, kind text, company text not null, round text, on_date date, lead text, first_investment text);
-- who loaded what through the Upload screen
create table if not exists cbci.upload(
  id serial primary key, at timestamptz not null default now(), who text not null, kind text not null, filename text not null, summary jsonb not null);
-- what "Undo last upload" needs: the rows the latest upload changed, before and after
alter table cbci.upload add column if not exists file_hash text;
alter table cbci.upload add column if not exists dataset_id text;
alter table cbci.upload add column if not exists replaced jsonb;
alter table cbci.upload add column if not exists undone_at timestamptz;
create table if not exists cbci.undo_row(
  id serial primary key, upload_id int not null, tbl text not null, row_id int not null, before jsonb, after jsonb not null);
-- companies added by hand have source 'team'; a removed one is remembered here, so every open screen drops it
create table if not exists cbci.removed(company_id int primary key, version bigint not null);
-- how the columns of a list were matched, so the next file with the same columns starts that way
create table if not exists cbci.import_match(heads text primary key, match jsonb not null, who text not null, at timestamptz not null default now());
-- the Playground: each person's own lists. Only which company a row is gets stored, not a copy of our figures
create table if not exists cbci.play_list(
  id serial primary key, owner text not null, name text not null, filename text not null, columns jsonb not null, at timestamptz not null default now());
create index if not exists play_list_owner on cbci.play_list(owner);
create table if not exists cbci.play_row(
  list_id int not null references cbci.play_list(id) on delete cascade, row int not null, cells jsonb not null, rec jsonb not null,
  state text not null, company_id int references cbci.company(id) on delete set null, why text not null default '', options int[] not null default '{}',
  note text not null default '', primary key(list_id, row));
create index if not exists play_row_company on cbci.play_row(company_id);
-- 'team' marks three-year figures typed in for a company that is not in the CODISSIA file
alter table cbci.codissia add column if not exists source text not null default 'file';
-- how many questions each person had read by AI, per day. The questions themselves are not kept
create table if not exists cbci.ask_day(day date not null, who text not null, n int not null, primary key(day, who));
-- a password given by an Admin works until temp_until, and only to choose one's own. Sign-ins from before signin_after are refused
alter table cbci.app_user add column if not exists temp_until timestamptz;
alter table cbci.app_user add column if not exists signin_after timestamptz;
-- who asked for a new password on the sign-in page. After Ignore, asking again is not shown for an hour
create table if not exists cbci.password_ask(email text primary key, at timestamptz not null default now(), quiet_until timestamptz);
-- who added, deleted or helped whom. Never a password
create table if not exists cbci.people_log(id serial primary key, at timestamptz not null default now(), who text not null, did text not null, person text not null);
do $$ declare t text; begin
  for t in select tablename from pg_tables where schemaname='cbci' loop
    execute format('alter table cbci.%I enable row level security', t);
  end loop; end $$;
