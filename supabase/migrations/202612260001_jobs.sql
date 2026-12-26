create table public.jobs(
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
 input_hash text not null check(input_hash ~ '^[0-9a-f]{64}$'),
 mime text not null check(mime in ('application/pdf','image/jpeg','image/png')),
 state text not null default 'queued' check(state in ('queued','running','completed','failed','cancelled','unavailable')),
 created_at timestamptz not null default now(),
 expires_at timestamptz not null default now()+interval '24 hours',
 pages smallint check(pages between 1 and 5),
 result jsonb,
 check(state <> 'completed' or (pages is not null and result is not null and (result->>'input_sha256'=input_hash) is true))
);
alter table public.jobs enable row level security;
revoke all on public.jobs from public,anon,authenticated;
grant select,delete,insert(input_hash,mime) on public.jobs to authenticated;
grant all on public.jobs to service_role;
create policy own_jobs on public.jobs for select to authenticated using(owner_id=(select auth.uid()) and expires_at>now());
create policy own_create on public.jobs for insert to authenticated with check(owner_id=(select auth.uid()) and state='queued' and result is null);
create policy own_delete on public.jobs for delete to authenticated using(owner_id=(select auth.uid()) and state='cancelled');

create table public.job_usage(owner_id uuid not null,day date not null,n int not null,primary key(owner_id,day));
alter table public.job_usage enable row level security;
revoke all on public.job_usage from public,anon,authenticated;
grant all on public.job_usage to service_role;
create function public.bound_jobs() returns trigger language plpgsql security definer set search_path='' as $$
declare used int;
begin
 insert into public.job_usage values(new.owner_id,current_date,1)
 on conflict(owner_id,day) do update set n=public.job_usage.n+1 returning n into used;
 if used>5 or exists(select 1 from public.jobs where owner_id=new.owner_id and state in ('queued','running') and expires_at>now()) then
  raise exception 'job limit';
 end if;
 return new;
end;$$;
create trigger job_limit before insert on public.jobs for each row execute function public.bound_jobs();

create function public.cancel_own(target uuid) returns void language sql security definer set search_path='' as $$
 update public.jobs set state='cancelled',result=null where id=target and owner_id=auth.uid()
$$;
revoke all on function public.cancel_own(uuid) from public,anon;
grant execute on function public.cancel_own(uuid) to authenticated;

insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
 values('bills','bills',false,10000000,array['application/pdf','image/jpeg','image/png']);
create policy bill_upload on storage.objects for insert to authenticated with check(
 bucket_id='bills' and exists(select 1 from public.jobs j where j.owner_id=(select auth.uid()) and j.state='queued'
 and name=j.owner_id::text||'/'||j.id::text||'/input'));
create policy bill_read on storage.objects for select to authenticated using(
 bucket_id='bills' and exists(select 1 from public.jobs j where j.owner_id=(select auth.uid()) and
 name like j.owner_id::text||'/'||j.id::text||'/%'));
create policy bill_delete on storage.objects for delete to authenticated using(
 bucket_id='bills' and exists(select 1 from public.jobs j where j.owner_id=(select auth.uid()) and j.state='cancelled'
 and name like j.owner_id::text||'/'||j.id::text||'/%'));
