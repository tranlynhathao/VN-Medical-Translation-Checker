import assert from "node:assert/strict";
import { createHash, randomBytes } from "node:crypto";
import { test } from "node:test";
import { blobSha256, sha256 } from "../lib/sha256.js";

const real = (data) => createHash("sha256").update(data).digest("hex");

test("the digest matches Node's for any length and any way of cutting it", () => {
  for (const length of [0, 1, 55, 56, 63, 64, 65, 119, 128, 1000, 100_003]) {
    const data = randomBytes(length);
    for (const step of [1, 7, 64, 4096]) {
      const hash = sha256();
      for (let at = 0; at < length; at += step) hash.update(data.subarray(at, at + step));
      assert.equal(hash.hex(), real(data), `${length} bytes by ${step}`);
    }
  }
});

test("a Blob is hashed piece by piece", async () => {
  const data = randomBytes(3_000_000);
  assert.equal(await blobSha256(new Blob([data])), real(data));
});
