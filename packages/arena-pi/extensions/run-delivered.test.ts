import assert from "node:assert/strict";
import test from "node:test";
import { appendDelivered } from "./context.ts";

test("lines delivered inside a run follow the snippet once", () => {
  const text = appendDelivered("printed\n1\nCALLS 1 compile", [
    { sections: [["", "Untried in n2: s1 10 tok"], ["Updates", "filed"]], kinds: ["ideas"] },
    { sections: [["", "Untried in n2: s1 10 tok"]], kinds: ["ideas"] },
  ]);
  assert.equal(text, "printed\n1\nCALLS 1 compile\n\nUntried in n2: s1 10 tok\nUpdates\nfiled");
});

test("no delivered lines leaves the snippet unchanged", () => {
  assert.equal(appendDelivered("only", []), "only");
  assert.equal(appendDelivered("", [{ sections: [[]] }]), "");
});
