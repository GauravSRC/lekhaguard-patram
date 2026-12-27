import { useState } from "react";
import {
  FileText,
  ArrowUpRight,
  ChartNoAxesCombined,
  BookOpen,
} from "lucide-react";
import legacy from "./generated/legacy-smoke.json";
import preflight from "./generated/preflight.json";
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
  tokens: number;
  pixels: number;
  attempted_fields: number;
  auto_docs: number;
  auto_correct: number;
  accepted_sources: number;
  upper_error95_by_source: number | null;
  ci95: [number, number] | null;
  business_accuracy: number | null;
  critical_accuracy: number | null;
  extraction_accuracy: number | null;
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
  manifest: {
    test: string;
    precision: string;
    repo_ref: string;
    physical_calls: number;
    experiment_fingerprint: string;
    fresh_ms: number[];
    thresholds: Record<string, Record<string, number>>;
    decoding_mode: string;
  } | null;
};
const names = [
  "Single pass",
  "Checks",
  "Uniform re-read",
  "Adaptive reread",
  "Adaptive + calibration",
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
  const run = rows.find((x) => x.slice === "all" && x.arm === "B4");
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
      {!data.manifest ? (
        <aside className="run-note">
          <div>
            <strong>
              {t(
                "Kaggle smoke · 3 responses parsed, 0 of 11 observations usable",
                "Kaggle जाँच · 3 उत्तर पढ़े गए, 11 में से कोई मान उपयोगी नहीं",
              )}
            </strong>
            <p>
              {t(
                "Patram marked every field unclear on the invoice, its total reread and a receipt. No benchmark cases ran (0/420). Accuracy, coverage and calibration remain unmeasured.",
                "बिल, दोबारा पढ़े कुल और रसीद के सभी मान अस्पष्ट थे। 420 में से कोई केस नहीं चला। सटीकता, कवरेज और अंशांकन का मापन शेष है।",
              )}
            </p>
            <p>
              {t("Generation on one T4", "एक T4 पर जनरेशन")} ·{" "}
              {preflight.generation_ms
                .map((ms) => (ms / 1000).toFixed(3))
                .join(" / ")}{" "}
              s · {preflight.output_tokens.join(" / ")}{" "}
              {t("output tokens", "आउटपुट टोकन")}
            </p>
            <p>
              {t("Earlier run", "पहली जाँच")} {legacy.source_sha.slice(0, 7)} ·{" "}
              {t(
                "All four calls failed structured validation.",
                "चारों उत्तर संरचना जाँच में विफल हुए।",
              )}
            </p>
          </div>
          <a href="/evidence/development-smoke.json">
            {t("Run log", "जाँच विवरण")} · {preflight.source_sha.slice(0, 7)}{" "}
            <ArrowUpRight />
          </a>
        </aside>
      ) : (
        <aside className="run-note">
          <div>
            <strong>
              {t("Recorded evaluation", "रिकॉर्ड किया गया मूल्यांकन")} ·{" "}
              {data.manifest.test} · {data.manifest.repo_ref.slice(0, 10)}
            </strong>
            <p>
              {data.manifest.decoding_mode} ·{" "}
              {t("Locked B4 rank limit", "B4 की तय सीमा")}{" "}
              {data.manifest.thresholds[domain].B4} ·{" "}
              {data.manifest.physical_calls}{" "}
              {t(
                "physical calls across the benchmark. Times below include shared reads. Thresholds apply on the test split.",
                "कुल मॉडल कॉल। नीचे समय में साझा पठन शामिल हैं। सीमाएँ परीक्षण पर लागू हैं।",
              )}
            </p>
          </div>
          <a
            href={"/evidence/" + data.manifest.experiment_fingerprint + ".json"}
          >
            {t("Full results", "पूर्ण परिणाम")} <ArrowUpRight />
          </a>
        </aside>
      )}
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
      {run?.attempted ? (
        <details className="run-note breakdown">
          <summary>
            {t(
              "B4 · Field and document results",
              "B4 · फ़ील्ड और दस्तावेज़ के परिणाम",
            )}
          </summary>
          <p>
            {t("Correct automatic documents", "सही स्वचालित दस्तावेज़")}{" "}
            {run.auto_correct}/{run.auto_docs} ·{" "}
            {t("Required fields together", "सभी आवश्यक फ़ील्ड")}{" "}
            {pc(run.critical_accuracy)} · {t("Business checks", "गणना जाँच")}{" "}
            {pc(run.business_accuracy)}
          </p>
          <p>
            {run.accepted_sources}{" "}
            {t("accepted source groups", "स्वीकृत स्रोत समूह")} · {run.tokens}{" "}
            {t("tokens", "टोकन")} · {run.pixels.toLocaleString("en-US")}{" "}
            {t("pixels", "पिक्सेल")}
          </p>
          {run.ci95 && (
            <p>
              {t("Source bootstrap interval", "स्रोत बूटस्ट्रैप अंतराल")} 95% ·{" "}
              {run.ci95.map(pc).join(" – ")}
            </p>
          )}
          {run.upper_error95_by_source != null && (
            <p>
              {t(
                "One-sided 95% source error upper bound",
                "स्रोत त्रुटि की 95% ऊपरी सीमा",
              )}{" "}
              · {pc(run.upper_error95_by_source)}
            </p>
          )}
          {rows
            .filter((r) => r.arm === "B4" && r.slice.startsWith("field/"))
            .map((r) => (
              <p key={r.slice}>
                {r.slice.slice(6)} · {r.correct}/{r.accept}{" "}
                {t("correct among accepted", "सही स्वीकृत")} ·{" "}
                {r.attempted_fields} {t("scored opportunities", "जाँचे गए फ़ील्ड")}
              </p>
            ))}
        </details>
      ) : null}
      <div className="card comparison">
        <div className="bar">
          <h2>{t("Policy comparison", "नीति तुलना")}</h2>
          <span className="fixture">
            {data.manifest?.precision ?? t("Benchmark pending", "परीक्षण लंबित")}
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
                  "Read time",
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
            "Coverage is conditional on attempted cases. All fixtures and human edits are excluded. First passes are shared. Read time includes processing and excludes queue and model load. Only test results use frozen thresholds.",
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
                      (r) => r.arm === "B4" && r.slice.startsWith("stress/"),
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
                  B4 · {t("Accepted / planned", "स्वीकार / योजना")}{" "}
                  {pc(run.planned_coverage)}
                </p>
              </>
            )}
          </article>
        ))}
      </div>
      <footer>
        <span>
          {domain === "receipt"
            ? t(
                "CORD v2 · Indonesian receipts · annotated amounts only",
                "CORD v2 · इंडोनेशियाई रसीदें",
              )
            : t(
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
