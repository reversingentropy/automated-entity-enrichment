-- A reviewer decides only what an article in a language they read says.
-- Run after 15_desk_queue.sql and 16_desk_groups.sql. Re-runnable.
--
-- One record's card gathers every article about it, in whatever language: Tan
-- Eng Chye was one card for a Straits Times, a Zaobao and a Tamil Murasu article.
-- A reviewer who reads Chinese was dealt it, and was then asked whether to add
-- his Tamil name, which only the Tamil article gave and which they could not
-- read. They decide from the article, not from the model's translation of it, so
-- the page now asks them only what an article in their languages says, and
-- leaves the rest open: the proposals of the articles holding it stay without a
-- decision (prototype/desk.template.html, leftLinks). Here, the queue deals a
-- record to a reviewer only for a proposal they can read: an open proposal of the
-- Tamil article sends the record to a reader of Tamil, never back to the reader
-- of Chinese, who has done everything on it they can.
--
-- Each proposal is one entity in one article, so its language is its article's,
-- found on the card by the proposal's id (card.sources[].pid).

-- An article's language, by its outlet, read from the site's address alone, as the
-- page reads it (langOf in prototype/desk.template.html, src/shared/outlets.py).
-- Searching the whole link took a Berita Harian story about Lianhe Zaobao, with
-- "zaobao" in its path, for Chinese.
create or replace function public.link_lang(link text) returns text
language sql immutable as $$
  select case
           when h ~ 'zaobao' then 'zh'
           when h ~ 'beritaharian' then 'ms'
           when h ~ 'tamilmurasu' then 'ta'
           else 'en' end
  from (select lower(coalesce(substring(link from '^[a-zA-Z][a-zA-Z0-9+.-]*://([^/?#]*)'), link, '')) as h) site;
$$;

-- The languages a record can be read in: one per article (sql/15 first defined
-- it, searching the whole link).
create or replace function public.card_langs(card jsonb) returns text[]
language sql immutable as $$
  select coalesce(array_agg(distinct public.link_lang(s->>'link')), '{}')
  from jsonb_array_elements(coalesce(card->'sources', '[]'::jsonb)) s;
$$;

-- The language of the article behind one proposal on a card, as card_langs()
-- reads it; null when the card has no source for it.
create or replace function public.pid_lang(card jsonb, pid text) returns text
language sql immutable as $$
  select public.link_lang(s->>'link')
  from jsonb_array_elements(coalesce(card->'sources', '[]'::jsonb)) s
  where s->>'pid' = pid
  limit 1;
$$;

-- take_next, as in sql/15, with one more condition on "something left for me":
-- the open proposal is in a language this reviewer reads. A proposal whose
-- article the card does not list is open to anyone, so no record is stranded.
create or replace function public.take_next(langs text[] default null, grp text default 'all')
returns text
language plpgsql security definer set search_path = public as $$
declare
  me uuid := auth.uid();
  k text;
  n int;
  tried text[] := '{}';
  mine text[] := coalesce(take_next.langs, array['en', 'zh', 'ms', 'ta']);
begin
  if me is null or public.is_test_account() then
    return null;
  end if;
  -- One record at a time: however fast someone clicks, they hold at most one.
  delete from public.claims where reviewer = me;
  loop
    select d.key into k
    from public.deck d
    where (take_next.grp is null or take_next.grp = 'all' or d.grp = take_next.grp)
      and not d.settled
      and d.langs && mine
      -- something left for me, in a language I read: a proposal with no decision
      -- that closes it for me (a final one, or my own, or one I kept for review)
      and exists (select 1
                  from jsonb_array_elements_text(coalesce(d.card->'pids', '[]'::jsonb)) p(pid)
                  where coalesce(public.pid_lang(d.card, p.pid) = any(mine), true)
                    and not exists (select 1 from public.reviews r
                                    where r.pid = p.pid::bigint
                                      and (r.verdict <> 'unsure' or r.reviewer = me
                                           or coalesce(r.decision->'kept_by', '[]'::jsonb) ? me::text)))
      and not (d.key = any(tried))
      and not exists (select 1 from public.claims c
                      where c.card_key = d.key and public.hold_live(c.claimed_at))
    order by d.grp = 'new records', d.newest desc nulls last, d.ord, d.key
    limit 1
    for update of d skip locked;
    if k is null then
      return null;
    end if;
    insert into public.claims (card_key, reviewer, claimed_at) values (k, me, now())
    on conflict (card_key) do update set reviewer = excluded.reviewer, claimed_at = excluded.claimed_at
      where not public.hold_live(public.claims.claimed_at) or public.claims.reviewer = excluded.reviewer;
    get diagnostics n = row_count;
    if n > 0 then
      return k;
    end if;
    tried := tried || k;
  end loop;
end;
$$;

grant execute on function public.link_lang(text), public.card_langs(jsonb), public.pid_lang(jsonb, text)
  to authenticated, service_role;
grant execute on function public.take_next(text[], text) to authenticated;

-- deck.langs is stored, so cards written before link_lang read the site's address alone keep the languages
-- worked out then (a Berita Harian story about Lianhe Zaobao counted as Chinese). Rewriting such a card works
-- them out again; its settle trigger runs with it and finds what it already holds.
update public.deck set card = card where langs is distinct from public.card_langs(card);
