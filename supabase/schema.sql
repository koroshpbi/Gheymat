-- Run once in the Supabase SQL editor. NOTE: written without a Postgres instance available to test it; run it and report any error.
create table if not exists search_requests(
  id uuid primary key default gen_random_uuid(), query text not null check (char_length(query) between 2 and 100), norm text not null,
  status text not null default 'pending' check (status in ('pending','running','done','failed')),
  error text, ip_hash text, created_at timestamptz not null default now(), started_at timestamptz, done_at timestamptz);
alter table search_requests add column if not exists started_at timestamptz;
alter table search_requests add column if not exists ip_hash text;
create unique index if not exists one_open_per_query on search_requests(norm) where status in ('pending','running');
alter table search_requests enable row level security;
drop policy if exists anon_insert on search_requests;
revoke all on search_requests from anon, authenticated;  -- anonymous visitors touch the table ONLY through the two functions below

create or replace function submit_request(q text, n text) returns jsonb language plpgsql security definer set search_path = public as $$
declare ip text := md5(coalesce((current_setting('request.headers', true))::json->>'x-forwarded-for', '?')); ex search_requests; rid uuid;
begin
  q := btrim(q); n := btrim(n);
  if char_length(q) not between 2 and 100 or char_length(n) < 2 or q !~ '[[:alpha:]]' then raise exception 'invalid_query'; end if;
  -- duplicate: attach to the open request, or to a fresh result (< 6h) of the same query; never return an id that does not exist
  select * into ex from search_requests where norm = n and (status in ('pending','running') or (status = 'done' and done_at > now() - interval '6 hours')) order by created_at desc limit 1;
  if found then return jsonb_build_object('id', ex.id, 'status', ex.status, 'duplicate', true); end if;
  if (select count(*) from search_requests where ip_hash = ip and created_at > now() - interval '1 hour') >= 10 then raise exception 'rate_limited'; end if;
  if (select count(*) from search_requests where created_at > now() - interval '1 hour') >= 60 then raise exception 'busy'; end if;
  begin
    insert into search_requests(query, norm, ip_hash) values (q, n, ip) returning id into rid;
  exception when unique_violation then  -- lost a race with an identical request
    select * into ex from search_requests where norm = n and status in ('pending','running') limit 1;
    return jsonb_build_object('id', ex.id, 'status', ex.status, 'duplicate', true);
  end;
  return jsonb_build_object('id', rid, 'status', 'pending', 'duplicate', false);
end $$;
create or replace function request_status(rid uuid) returns jsonb language sql security definer set search_path = public as $$
  select jsonb_build_object('status', status, 'error', error) from search_requests where id = rid $$;
grant execute on function submit_request(text, text), request_status(uuid) to anon;
