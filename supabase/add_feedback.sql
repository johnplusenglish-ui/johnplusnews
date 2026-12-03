-- johnplusnews: star ratings and notes for John, left under each article by any reader.
-- Run once in the Supabase project uovqsqnxcgvefxpxntcj (SQL editor). Safe to run twice.
--
-- One row per "Send": the story, the level being read, 1 to 5 stars and an optional note.
-- No name, no email, no user id, no IP address, no cookie. Anyone may add a row; only the teacher
-- (and the secret key used by John's local tracker) can read them. Nobody can change or delete a row from the site.

create table if not exists public.news_feedback (
  id         bigint generated always as identity primary key,
  slug       text not null check (char_length(slug) between 1 and 200),
  level      text not null default '' check (level in ('', 'core', 'intermediate', 'advanced')),
  stars      smallint not null check (stars between 1 and 5),
  note       text not null default '' check (char_length(note) <= 1000),
  device     text not null default '' check (device in ('', 'phone', 'computer')),
  created_at timestamptz not null default now()
);
create index if not exists news_feedback_time_idx on public.news_feedback (created_at desc);
create index if not exists news_feedback_slug_idx on public.news_feedback (slug);

alter table public.news_feedback enable row level security;

drop policy if exists "news feedback add"  on public.news_feedback;
drop policy if exists "news feedback read" on public.news_feedback;
create policy "news feedback add"  on public.news_feedback for insert to anon, authenticated with check (true);
create policy "news feedback read" on public.news_feedback for select to authenticated using (public.news_is_teacher());

revoke all on public.news_feedback from anon, authenticated;
grant insert on public.news_feedback to anon, authenticated;
grant select on public.news_feedback to authenticated;
