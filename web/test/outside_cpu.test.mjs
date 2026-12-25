import assert from "node:assert/strict";
import { test } from "node:test";
import { outsideSeconds, parse } from "../../scripts/outside_cpu.mjs";

test("only processes outside the run's tree are counted", () => {
  const before = parse("  1     0   1:00.00\n 10     1   0:05.00\n 11    10 1:00:00.00\n 20     1   0:10.00\n");
  const after = parse("  1     0   1:01.00\n 10     1   0:09.00\n 11    10 1:00:30.00\n 12    11   0:07.00\n 20     1   0:12.50\n 30     1   0:00.50\n");
  assert.equal(after.get(11).seconds, 3630);
  // 1 s of process 1, 2.5 s of process 20 and the new process 30; nothing of 10, 11 or 12.
  assert.equal(outsideSeconds(before, after, 10), 4);
});
