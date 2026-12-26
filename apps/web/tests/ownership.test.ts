import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PGlite } from "@electric-sql/pglite";
test("Postgres RLS enforces two guest identities with local auth and storage schemas", async () => {
  const db = new PGlite();
  const a = "00000000-0000-4000-8000-000000000001",
    b = "00000000-0000-4000-8000-000000000002";
  await db.exec(
    "create role anon; create role authenticated; create role service_role bypassrls; create schema auth; create schema storage; create table auth.users(id uuid primary key); create function auth.uid() returns uuid language sql stable as $$select current_setting('test.uid')::uuid$$; create table storage.buckets(id text,name text,public boolean,file_size_limit int,allowed_mime_types text[]); create table storage.objects(bucket_id text,name text); alter table storage.objects enable row level security; grant usage on schema auth,storage to authenticated; grant select,insert,delete on storage.objects to authenticated;",
  );
  await db.query("insert into auth.users values ($1),($2)", [a, b]);
  await db.exec(
    readFileSync("../../supabase/migrations/202612260001_jobs.sql", "utf8"),
  );
  await db.exec("set role authenticated");
  const user = (uid: string) =>
    db.query("select set_config('test.uid',$1,false)", [uid]);
  const insert = () =>
    db.query<{ id: string }>(
      "insert into jobs(input_hash,mime) values(repeat('a',64),'image/png') returning id",
    );
  await user(a);
  const id = (await insert()).rows[0].id;
  const put = () =>
    db.query("insert into storage.objects values('bills',$1)", [
      a + "/" + id + "/input",
    ]);
  await put();
  await assert.rejects(insert());
  await assert.rejects(db.query("update jobs set state='completed'"));
  await user(b);
  await insert();
  assert.equal(
    (await db.query("select * from jobs where id=$1", [id])).rows.length,
    0,
  );
  assert.equal(
    (await db.query("select * from storage.objects")).rows.length,
    0,
  );
  await assert.rejects(put());
  await db.query("select cancel_own($1)", [id]);
  await user(a);
  assert.equal(
    (await db.query<{ state: string }>("select state from jobs")).rows[0].state,
    "queued",
  );
  await db.query("select cancel_own($1)", [id]);
  await db.exec("delete from storage.objects; delete from jobs");
  assert.equal((await db.query("select * from jobs")).rows.length, 0);
  await db.close();
});
