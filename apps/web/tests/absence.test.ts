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
