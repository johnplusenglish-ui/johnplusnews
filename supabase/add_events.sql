-- johnplusnews: anonymous reading events from every visitor, signed in or not.
-- Run once in the Supabase project uovqsqnxcgvefxpxntcj (SQL editor). Safe to run twice.
--
-- One row per event: a story opened at a level, a story read to the end, a task checked (first try only),
-- or a worksheet PDF downloaded. No name, no email, no user id, no IP address, no cookie: nothing in a row
-- says who sent it. Anyone may add a row; only the teacher can read them (the Teacher view, All readers tab).

create table if not exists public.news_events (
  id         bigint generated always as identity primary key,
  kind       text not null check (kind in ('open', 'finish', 'check', 'pdf')),
  slug       text not null check (char_length(slug) between 1 and 200),
  level      text not null default '' check (level in ('', 'core', 'intermediate', 'advanced')),
  task       text not null default '' check (char_length(task) <= 60),
  score      smallint check (score between 0 and 200),
  total      smallint check (total between 0 and 200),
  device     text not null default '' check (device in ('', 'phone', 'computer')),
  created_at timestamptz not null default now()
);
create index if not exists news_events_time_idx on public.news_events (created_at desc);
create index if not exists news_events_slug_idx on public.news_events (slug, kind);

alter table public.news_events enable row level security;

drop policy if exists "news events add"  on public.news_events;
drop policy if exists "news events read" on public.news_events;
create policy "news events add"  on public.news_events for insert to anon, authenticated with check (true);
create policy "news events read" on public.news_events for select to authenticated using (public.news_is_teacher());

-- visitors can only add rows; nobody can change or delete them from the site
revoke all on public.news_events from anon, authenticated;
grant insert on public.news_events to anon, authenticated;
grant select on public.news_events to authenticated;
