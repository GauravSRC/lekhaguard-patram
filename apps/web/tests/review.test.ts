import { test } from "node:test";
import assert from "node:assert/strict";
import {
  fixtures,
  revise,
  arithmetic,
  csvCell,
  dataFile,
  pennies,
} from "../app/review";
test("approval invalidated and original unchanged after editing", () => {
  const machine = fixtures[0].result,
    f = machine.fields[7];
  const a = { machine, history: [], approved: null };
  assert.equal(arithmetic(a), "fail");
  const b = revise(a, f, "16520.00", "printed label");
  assert.equal(arithmetic(b), "pass");
  const ok = { ...b, approved: 1 };
  assert.match(dataFile(ok, "csv"), /16520.00/);
  const c = revise(ok, f, "16521", "check");
  assert.equal(arithmetic(c), "fail");
  assert.throws(() => dataFile(c, "json"));
  assert.equal(c.machine.fields[7].raw, "17000.00");
  assert.equal(c.history.length, 2);
  assert.equal(pennies(""), null);
  assert.equal(pennies("0.00"), 0n);
});
test("CSV quotes formula-like and multiline fields", () => {
  for (const s of [
    " =1+2",
    "@risk",
    "-3",
    "\tdata",
    "+1",
    "\u200b=payload",
    "\uFEFF@input",
  ])
    assert.ok(csvCell(s).startsWith("\"'"));
  assert.equal(csvCell('a,"b"\n'), '"a,""b""\n"');
});
