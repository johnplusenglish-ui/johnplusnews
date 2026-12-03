-- johnplusnews: the public star average for one article, shown under its headline.
-- Run once in the Supabase project uovqsqnxcgvefxpxntcj (SQL editor), after add_feedback.sql. Safe to run twice.
--
-- Returns only the number of ratings and the average stars. Notes, levels, devices and times stay private:
-- the news_feedback table itself remains unreadable to visitors.

create or replace function public.news_rating(p_slug text)
returns table (n integer, avg_stars numeric)
language sql
stable
security definer
set search_path = public
as $$
  select count(*)::integer, round(avg(stars)::numeric, 1)
  from public.news_feedback
  where slug = p_slug;
$$;

revoke all on function public.news_rating(text) from public;
grant execute on function public.news_rating(text) to anon, authenticated;
