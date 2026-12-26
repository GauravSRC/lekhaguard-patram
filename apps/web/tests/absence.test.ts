import { test } from "node:test";
import assert from "node:assert/strict";
import { fixtures, revise, arithmetic, value, pending } from "../app/review";
test("optional absence stays null, required fields must be resolved", () => {
  const machine = fixtures[1].result;
  const record = { machine, history: [], approved: null };
  const tax = machine.fields[6];
  const checked = revise(record, tax, "", "no tax line", false, true);
  assert.equal(value(checked, tax), null);
  assert.equal(pending(checked, tax), false);
  assert.equal(arithmetic(checked), "unknown");
  assert.throws(() =>
    revise(record, machine.fields[7], "", "missing", false, true),
  );
});

test("only a clean optional absence can pass without manual approval", () => {
  const machine = fixtures[1].result;
  const record = { machine, history: [], approved: null };
  const absent = {
    ...machine.fields[6],
    raw: null,
    normalized: null,
    status: "abstain" as const,
    reasons: ["optional_absence"],
  };
  assert.equal(pending(record, absent), false);
  assert.equal(pending(record, { ...absent, key: "total" }), true);
  assert.equal(
    pending(record, {
      ...absent,
      reasons: ["optional_absence", "provider_failure"],
    }),
    true,
  );
});
