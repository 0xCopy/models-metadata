import { Grammar } from "./oracle.ts";
import { readFileSync } from "node:fs";
const g = new Grammar(readFileSync("../grammar.v0.paths.tsv", "utf8"));
const doc = JSON.parse(readFileSync("../../examples/facts/openai.gpt-6.1-sol.api.json", "utf8"));
console.log("clean", g.check(doc));
const bad = { ...doc, bogus: 1, rate_limits: { concurrency: { scope: "galaxy", requests: "many" } } };
console.log("bad", g.check(bad));
console.log("listing", g.checkListingItem({ id: "m", describedby: [{ mediaType: "application/json", digest: "sha256:abc", size: 3 }] }));
