// Checks that lib/agentgate-contract.ts agrees with contract.json and examples.json. tests/unit/test_contract.py does the same for Python.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import * as c from "../lib/agentgate-contract.ts";

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), "utf8"));
const contract = read("contract.json");
const { valid, invalid } = read("examples.json");
const schemas = {
  event: c.event,
  approval: c.approval,
  approval_decision: c.approvalDecision,
  safeguards: c.safeguards,
  safeguards_patch: c.safeguardsPatch,
  session: c.session,
  outbox_item: c.outboxItem,
  demo_state: c.demoState,
  api_error: c.apiError,
};
const sorted = (values) => [...values].sort();

assert.deepEqual(sorted(Object.keys(valid)), sorted(Object.keys(schemas)));
for (const [name, schema] of Object.entries(schemas)) assert.deepEqual(schema.parse(valid[name]), valid[name], name);
for (const { format, change, why } of invalid)
  assert.equal(schemas[format].safeParse({ ...valid[format], ...change }).success, false, why);

assert.equal(c.safeguards.safeParse({ R1: true }).success, false, "safeguards need every rule");
assert.deepEqual(sorted(c.toolName.options), sorted(Object.keys(contract.tools)));
assert.deepEqual(sorted(c.ruleId.options), sorted(Object.keys(contract.rules)));
assert.deepEqual(sorted(c.reasonCode.options), sorted(Object.keys(contract.reason_codes)));
assert.deepEqual(
  sorted(c.switchableRule.options),
  sorted(Object.keys(contract.rules).filter((rule) => contract.rules[rule].switchable)),
);

console.log(`Contract OK: ${Object.keys(schemas).length} formats, ${invalid.length} refused examples.`);
