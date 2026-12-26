import { useState } from "react";
import {
  FileText,
  ArrowUpRight,
  ChartNoAxesCombined,
  BookOpen,
} from "lucide-react";
import raw from "./generated/reports.json";
import type { T } from "./upload";
type Row = {
  arm: string;
  domain: string;
  split: string;
  slice: string;
  planned: number;
  attempted: number;
  completed: number;
  failed: number;
  unattempted: number;
  accept: number;
  correct: number;
  review: number;
  abstain: number;
  accuracy: number | null;
  coverage: number | null;
  planned_coverage: number | null;
  model_ms: number;
  calls: number;
  risk: number | null;
};
const data = raw as unknown as {
  slices: Row[];
  curves: Row[];
  failures: {
    arm: string;
    domain: string;
    split: string;
    error: string;
    stress: string;
    field?: string;
  }[];
  manifest: { test: string; precision: string } | null;
};
const names = [
  "Single pass",
  "Rules",
  "Uniform re-read",
  "Adaptive bands",
  "Calibrated bands",
];
export default function Evaluation({ t }: { t: T }) {
  const [domain, pick] = useState("invoice"),
    [split, select] = useState("test");
  const match = (r: { split: string; domain: string }) =>
    r.domain === domain && r.split === split;
  const rows = data.slices.filter(match);
  const planned = (domain === "invoice" ? [120, 60, 60] : [40, 40, 100])[
    ["development", "calibration", "test"].indexOf(split)
  ];
  const un = t("Not measured", "मापा नहीं गया");
  const pc = (x: number | null | undefined) =>
    x == null ? un : (100 * x).toFixed(1) + "%";
  const run = rows.find((x) => x.slice === "all" && x.arm === "B3");
  const failures = data.failures.filter(match);
  const repo = "https://github.com/GauravSRC/lekhaguard-patram/blob/main/";
  return (
    <main className="wrap results">
      <div className="heading">
        <div>
          <div className="crumb">
            <ChartNoAxesCombined /> {t("Track 3 · Zero silent errors", "ट्रैक 3")}
          </div>
          <h1>{t("Evaluation", "मूल्यांकन")}</h1>
        </div>
        <a href={repo + "docs/evaluation.md"} className="btn">
          <BookOpen />
          {t("Reproduce", "पुनः चलाएँ")}
          <ArrowUpRight />
        </a>
      </div>
      <div className="line choose">
        <div className="switch">
          {["invoice", "receipt"].map((d) => (
            <button key={d} aria-pressed={domain === d} onClick={() => pick(d)}>
              {d === "invoice"
                ? t("Synthetic invoices", "कृत्रिम बिल")
                : "CORD v2"}
            </button>
          ))}
        </div>
        <select
          aria-label="Split"
          value={split}
          onChange={(e) => select(e.target.value)}
        >
          <option value="development">{t("Development", "विकास")}</option>
          <option value="calibration">{t("Calibration", "अंशांकन")}</option>
          <option value="test">{t("Held-out test", "अंतिम जाँच")}</option>
        </select>
      </div>
      <div className="stats">
        {[
          [t("Planned cases", "नियोजित"), planned],
          [t("Attempted", "प्रयास"), run?.attempted ?? 0],
          [t("Completed", "पूर्ण"), run?.completed ?? 0],
          [t("Failed", "विफल"), run?.failed ?? 0],
          [t("Unattempted", "शेष"), run?.unattempted ?? planned],
        ].map(([label, v]) => (
          <div className="card" key={label}>
            {label}
            <b>{v}</b>
          </div>
        ))}
      </div>
      <div className="card comparison">
        <div className="bar">
          <h2>{t("Policy comparison", "नीति तुलना")}</h2>
          <span className="fixture">
            {data.manifest?.precision ?? t("Pending Patram run", "पठन लंबित")}
          </span>
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Method",
                  "Correct / accepted",
                  "Accuracy",
                  "Coverage",
                  "Review / abstain",
                  "Calls",
                  "Model time",
                ].map((c, i) => (
                  <th key={c}>
                    {t(
                      c,
                      [
                        "विधि",
                        "सही / स्वीकार",
                        "सटीकता",
                        "कवरेज",
                        "जाँच / अनुत्तरित",
                        "कॉल",
                        "समय",
                      ][i],
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {names.map((n, i) => {
                const r = rows.find(
                  (a) => a.slice === "all" && a.arm === "B" + i,
                );
                return (
                  <tr key={n}>
                    <td>
                      <b>B{i}</b> {n}
                    </td>
                    <td>{r?.attempted ? r.correct + " / " + r.accept : un}</td>
                    <td>{pc(r?.accuracy)}</td>
                    <td>{pc(r?.coverage)}</td>
                    <td>{r?.attempted ? r.review + " / " + r.abstain : un}</td>
                    <td>{r?.attempted ? r.calls : un}</td>
                    <td>{r?.attempted ? r.model_ms + " ms" : un}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p>
          {t(
            "Coverage is conditional on attempted cases. All fixtures and human edits are excluded. First passes are shared. Model time excludes queue and load time.",
            "कवरेज प्रयास किए मामलों पर आधारित है। नमूने और मानव बदलाव बाहर हैं। पहला पठन साझा है।",
          )}
        </p>
      </div>
      <div className="columns">
        {["risk", "stress"].map((key, i) => (
          <article className="card block" key={key}>
            <h2>
              {i
                ? t("Stress slices & failures", "कठिन उदाहरण")
                : t("Risk, coverage & cost", "जोखिम, कवरेज और लागत")}
            </h2>
            {!run?.attempted ? (
              <>
                <b>{un}</b>
                <p>
                  {i
                    ? t(
                        "Blur, missing values, conflicting pages, role confusion and printed instructions are in the synthetic plan.",
                        "धुंधलापन, गायब मान और विरोधी पृष्ठ योजना में हैं।",
                      )
                    : t(
                        "The operating point must be locked on calibration data before final testing. Test curves are descriptive.",
                        "अंतिम परीक्षण से पहले नीति तय होगी।",
                      )}
                </p>
              </>
            ) : i ? (
              <>
                <div className="scroll">
                  {rows
                    .filter(
                      (r) => r.arm === "B3" && r.slice.startsWith("stress/"),
                    )
                    .map((r) => (
                      <p key={r.slice}>
                        {r.slice} · {r.correct}/{r.accept} · {pc(r.coverage)}
                      </p>
                    ))}
                </div>
                {failures.slice(0, 4).map((r, j) => (
                  <p key={j}>
                    {r.arm} · {r.stress} · {r.field} · {r.error}
                  </p>
                ))}
              </>
            ) : (
              <>
                <img
                  alt="Risk coverage and compute curves"
                  src={"/evidence/" + domain + "-" + split + ".png"}
                />
                <p>
                  B3 · {t("Accepted / planned", "स्वीकार / योजना")}{" "}
                  {pc(run.planned_coverage)}
                </p>
              </>
            )}
          </article>
        ))}
      </div>
      <footer>
        <span>
          {t(
            "Target pilot · 30 independent test sources · 3 unseen layouts",
            "30 स्वतंत्र परीक्षण स्रोत · 3 नए लेआउट",
          )}
        </span>
        <a
          href={
            data.manifest
              ? "/evidence/manifest.json"
              : repo + "configs/eval_frozen.yaml"
          }
        >
          <FileText />
          {data.manifest
            ? "Run manifest"
            : t("Evaluation plan", "मूल्यांकन योजना")}
        </a>
      </footer>
    </main>
  );
}
