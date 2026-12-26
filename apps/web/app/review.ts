import type { Result, FieldResult, Provenance } from "./generated/result";
export type Revision = {
  key: string;
  value: string | null;
  reason: string;
  at: string;
  sourceVersion: string;
  action: "confirm" | "defer" | "correct" | "absent";
};
export type RecordState = {
  machine: Result;
  history: Revision[];
  approved: number | null;
};
export type Example = {
  id: string;
  title: string;
  subtitle: string;
  result: Result;
  images?: string[];
};
export const fields: Record<string, [string, string]> = {
  supplier: ["Supplier", "आपूर्तिकर्ता"],
  invoice_id: ["Invoice number", "बिल संख्या"],
  date: ["Invoice date", "बिल की तारीख"],
  currency: ["Currency", "मुद्रा"],
  subtotal: ["Subtotal", "उप-कुल"],
  discount: ["Discount", "छूट"],
  tax: ["Tax", "कर"],
  total: ["Grand total", "कुल राशि"],
};
export const fixtures: Example[] = [
  "Review needed",
  "Clean invoice",
  "Obscured number",
].map((subtitle, i) => {
  const title = "KT-24" + (81 + i);
  const values = [
    "Kavira Traders",
    title,
    "18/12/2026",
    "INR",
    "14200.00",
    "200.00",
    "2520.00",
    "16520.00",
  ];
  const provenance: Provenance = {
    origin: "fixture",
    precision: "none",
    run_id: "fixture-v1-" + i,
    arm: "fixture",
    threshold: 0,
    max_new_tokens: 0,
    per_page_additional_reads: 0,
  };
  const rows: FieldResult[] = Object.keys(fields).map((key, n) => {
    const issue = i === 0 && n === 7,
      missing = i === 2 && n === 1;
    const raw = missing ? null : issue ? "17000.00" : values[n];
    return {
      key,
      raw,
      normalized: raw,
      status: missing ? "abstain" : issue ? "review" : "accept",
      reasons: [
        missing
          ? "missing_answer"
          : issue
            ? "contradictory_values"
            : "visible_value",
      ],
      page: 1,
      crop: null,
      evidence: missing
        ? "Invoice no. —"
        : issue
          ? "Grand total   ₹16,520.00   ·   Cash tendered   ₹17,000.00"
          : fields[key][0] + "   " + raw,
      evidence_type: "page",
      limitations: "Illustrative page evidence only",
      checks: [],
      reads: 0,
      risk: 0,
      alternatives: issue ? ["17000.00", "16520.00"] : raw ? [raw] : [],
      provenance,
    };
  });
  const result: Result = {
    schema_version: 2,
    input_sha256: "0".repeat(64),
    domain: "invoice",
    required: ["supplier", "invoice_id", "date", "total"],
    status: i === 1 ? "accept" : i === 2 ? "abstain" : "review",
    business: [
      { name: "printed_arithmetic", status: i === 0 ? "fail" : "pass" },
    ],
    fields: rows,
    reads: [],
    provenance,
  };
  return { id: "fixture" + i, title, subtitle, result };
});
export function last(r: RecordState, k: string) {
  return r.history.findLast((x) => x.key === k);
}
export function value(r: RecordState, f: FieldResult) {
  const h = last(r, f.key);
  return h ? h.value : f.raw;
}
export const pending = (r: RecordState, f: FieldResult) => {
  const h = last(r, f.key);
  if (h) return h.action === "defer";
  if (
    !r.machine.required.includes(f.key) &&
    f.raw === null &&
    f.reasons.length === 1 &&
    f.reasons[0] === "optional_absence"
  )
    return false;
  return f.status !== "accept";
};
export function revise(
  r: RecordState,
  f: FieldResult,
  v: string,
  reason: string,
  defer = false,
  absent = false,
): RecordState {
  if (absent && (defer || r.machine.required.includes(f.key)))
    throw Error("Cannot omit required fields");
  if (!reason.trim() || (!defer && !absent && !v.trim()))
    throw Error("Value and reason required");
  return {
    ...r,
    approved: null,
    history: [
      ...r.history,
      {
        key: f.key,
        value: defer || absent ? null : v.trim(),
        reason: reason.trim(),
        at: new Date().toISOString(),
        sourceVersion: r.machine.provenance.run_id,
        action: absent
          ? "absent"
          : defer
            ? "defer"
            : v.trim() === f.raw
              ? "confirm"
              : "correct",
      },
    ],
  };
}
export const amountKeys = ["subtotal", "discount", "tax", "total"];
export function pennies(text: string | null) {
  if (!text) return null;
  const s = text.trim().replace(/^(INR|₹)\s*/i, "");
  if (
    !/^(?:\d{1,15}|\d{1,3}(?:,\d{3}){1,4}|\d{1,2}(?:,\d{2}){1,5},\d{3})(?:\.\d{1,2})?$/.test(
      s,
    )
  )
    return null;
  const [a, b = ""] = s.replaceAll(",", "").split(".");
  return BigInt(a) * 100n + BigInt(b.padEnd(2, "0"));
}
export function arithmetic(r: RecordState) {
  const [s, d, t, g] = amountKeys.map((k) => {
    const f = r.machine.fields.find((f) => f.key === k);
    return f ? pennies(value(r, f)) : null;
  });
  if (s === null || d === null || t === null || g === null) return "unknown";
  const delta = s - d + t - g;
  return delta >= -1n && delta <= 1n ? "pass" : "fail";
}
export function display(k: string, v: string | null, currency: string | null) {
  if (!v) return "—";
  if (!amountKeys.includes(k) || pennies(v) === null) return v;
  const amt = pennies(v)!;
  return (
    (currency === "INR" ? "₹" : "") +
    (amt / 100n).toLocaleString("en-IN") +
    "." +
    (amt % 100n).toString().padStart(2, "0")
  );
}
export function csvCell(s: string | null) {
  const str = s ?? "";
  return (
    '"' +
    (/^[\s\u0000-\u001f\u200b-\u200f\u2060\ufeff]*[=+\-@＝＋－＠]|^[\t\r\n]/u.test(
      str,
    )
      ? "'"
      : "") +
    str.replaceAll('"', '""') +
    '"'
  );
}
export function dataFile(record: RecordState, format: "json" | "csv") {
  if (
    record.approved !== record.history.length ||
    record.machine.fields.some((f) => pending(record, f))
  )
    throw Error("Unapproved");
  const entries = record.machine.fields.map((f) => ({
    field: f.key,
    value: value(record, f),
    original: f.raw,
    status: f.status,
    human_action: last(record, f.key)?.action ?? "",
    review: last(record, f.key)?.reason ?? "",
    origin: record.machine.provenance.origin,
  }));
  if (format === "json")
    return JSON.stringify(
      { ...record, reviewed: entries, arithmetic: arithmetic(record) },
      null,
      2,
    );
  return [Object.keys(entries[0]), ...entries.map((e) => Object.values(e))]
    .map((row) => row.map(csvCell).join(","))
    .join("\r\n");
}
