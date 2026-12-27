"use client";
import { useEffect, useState, useRef } from "react";
import {
  FolderOpen,
  Plus,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ArrowRight,
  Check,
  Minus,
  Maximize,
  ScanLine,
  CircleCheck,
  CircleHelp,
  Moon,
  Sun,
  FileText,
  Download,
  TriangleAlert,
  Pencil,
  X,
  FileJson2,
  FileSpreadsheet,
  ShieldCheck,
  Layers,
  Info,
  Languages,
  ExternalLink,
  Settings2,
  Clock3,
  Trash2,
  RotateCcw,
} from "lucide-react";
import Link from "next/link";
import { MotionConfig, motion } from "motion/react";
import {
  fixtures,
  last,
  pending,
  value,
  revise,
  arithmetic,
  display,
  fields,
  dataFile,
  pennies,
  amountKeys,
  type Example,
  type RecordState,
} from "./review";
import type { FieldResult } from "./generated/result";
import { Upload, erase, ready, type T } from "./upload";
import { Paper } from "./paper";
import Evaluation from "./results";
import reports from "./generated/reports.json";

import development from "./generated/development.json";
const examples = [
  ...(reports.recordings as unknown as Example[]),
  development as unknown as Example,
  ...fixtures,
];
type Dialog =
  | "help"
  | "export"
  | "upload"
  | "edit"
  | "inbox"
  | "delete"
  | "history"
  | "diagnostics";
function fresh(ex: Example): RecordState {
  return { machine: ex.result, history: [], approved: null };
}
function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-labelledby="dialog-title">
      <div className="line">
        <h2 id="dialog-title">{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function reason(f: FieldResult, t: T) {
  const items: Record<string, string> = {
    recovered_on_repeat: t(
      "Only the reread supplied a usable value.",
      "सही प्रारूप वाला मान दोबारा पढ़ने पर मिला।",
    ),
    optional_absence: t("Optional field left blank.", "वैकल्पिक फ़ील्ड खाली है।"),
    missing_on_repeat: t(
      "The reread did not confirm the first value.",
      "दूसरे पठन से पहले मान की पुष्टि नहीं हुई।",
    ),
    insufficient_calibration_evidence: t(
      "Too few reliable examples for automatic acceptance.",
      "स्वचालित स्वीकृति के लिए पर्याप्त उदाहरण नहीं।",
    ),
    threshold: t("This value needs manual verification.", "इस मान को स्वयं जाँचें।"),
    ambiguous_label: t(
      "Check the printed label. The model left it out or reported a different role.",
      "छपा लेबल जाँचें। मॉडल ने लेबल छोड़ा या अलग भूमिका बताई।",
    ),
    ambiguous_read: t("The value is unclear.", "मान स्पष्ट नहीं है।"),
    missing_answer: t(
      "No model value. Check the page and enter the printed value.",
      "मॉडल से मान नहीं मिला। पृष्ठ जाँचकर छपा मान दर्ज करें।",
    ),
    contradictory_values: t(
      "The readings disagree. Check the source.",
      "दोनों पठन अलग हैं। स्रोत जाँचें।",
    ),
    wrong_document: t("Unexpected document type.", "गलत दस्तावेज़।"),
    invalid_format: t("Check the printed format.", "प्रारूप जाँचें।"),
    visible_value: t("The model reported this value.", "मॉडल ने यह मान बताया।"),
    consistent_reads: t("Repeated readings agree.", "दोनों पठन समान हैं।"),
  };
  return f.reasons.map((r) => items[r] ?? r.replaceAll("_", " ")).join(" · ");
}
export default function Workspace({
  evaluation = false,
}: {
  evaluation?: boolean;
}) {
  const [hi, language] = useState(false),
    [dark, theme] = useState(false);
  const t: T = (en, h) => (hi ? h : en);
  const [example, choose] = useState(examples[0]),
    [record, update] = useState(() => fresh(examples[0]));
  const [active, select] = useState("total"),
    [filter, show] = useState(false),
    [zoom, scale] = useState(100),
    [page, go] = useState(1),
    [crop, region] = useState(false);
  const [modal, open] = useState<Dialog | null>(null),
    [notes, queue] = useState<string[]>([]),
    [saved, save] = useState(false),
    [format, as] = useState<"csv" | "json">("csv");
  const [draft, change] = useState(""),
    [why, explain] = useState(""),
    [error, warn] = useState("");
  const [live, keep] = useState<Example | null>(null);
  const preview = useRef<HTMLDivElement>(null);
  const all = record.machine.fields;
  const f = all.find((v) => v.key === active) ?? all[0];
  const toast = (message: string) =>
    queue((current) => [...current.slice(-2), message]);
  const currency = all.find((v) => v.key === "currency");
  const fmt = (row: FieldResult) =>
    display(
      row.key,
      value(record, row),
      currency ? value(record, currency) : null,
    );
  const label = (v: FieldResult) => fields[v.key]?.[hi ? 1 : 0] ?? v.key;
  const list = all.filter((v) => !filter || pending(record, v));
  const count = all.filter((v) => pending(record, v)).length;
  const origin = record.machine.provenance.origin;
  const fixture = origin === "fixture";
  const synthetic = fixture
    ? t("Engineering fixture", "परीक्षण नमूना")
    : origin === "live"
      ? t("Live reading", "लाइव पठन")
      : t("Recorded Patram", "रिकॉर्ड किया पठन");
  const smoke = example.id === development.id;
  const reread = record.machine.reads.find(
    (r) => r.targets.includes(f.key) && r.crop && r.page === f.page,
  );
  const readArea = f.crop ?? reread?.crop;
  const requiredLeft = all.filter(
    (row) => record.machine.required.includes(row.key) && pending(record, row),
  ).length;
  const problem = pending(record, f);
  const check = arithmetic(record);
  const titles = {
    help: t("Review guide", "सहायता"),
    export: t("Export review", "निर्यात करें"),
    upload: t("Upload invoice", "बिल अपलोड करें"),
    edit: label(f),
    inbox: t("Document inbox", "दस्तावेज़"),
    delete: t("Delete upload?", "अपलोड हटाएँ?"),
    history: t("Revision history", "बदलाव"),
    diagnostics: t("Diagnostics", "तकनीकी स्थिति"),
  };
  const liveRecords = useRef(new Map<string, RecordState>());
  function switchTo(ex: Example) {
    let next = fresh(ex);
    try {
      if (ex.result.provenance.origin === "live")
        next = liveRecords.current.get(ex.id) ?? next;
      const state = sessionStorage.getItem(
        ex.result.provenance.run_id + ":" + ex.id,
      );
      if (state && ex.result.provenance.origin !== "live") {
        const { history, approved } = JSON.parse(state);
        next = { ...next, history, approved };
      }
    } catch {}
    choose(ex);
    update(next);
    select(
      ex.result.provenance.origin === "recorded" && ex.id !== development.id
        ? "total"
        : (next.machine.fields.find((v) => pending(next, v))?.key ?? "total"),
    );
    show(false);
    scale(100);
    go(1);
    region(false);
    open(null);
    save(true);
  }
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      try {
        language(localStorage.getItem("lg-language") === "hi");
        theme(localStorage.getItem("lg-theme") === "dark");
      } catch {}
      switchTo(examples[0]);
    });
    return () => cancelAnimationFrame(frame);
  }, []);
  useEffect(() => {
    document.documentElement.lang = hi ? "hi" : "en";
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, [hi, dark]);
  useEffect(() => {
    if (!saved) return;
    if (origin === "live") {
      liveRecords.current.set(example.id, record);
      return;
    }
    try {
      sessionStorage.setItem(
        record.machine.provenance.run_id + ":" + example.id,
        JSON.stringify({ history: record.history, approved: record.approved }),
      );
    } catch {
      queueMicrotask(() => save(false));
    }
  }, [record, saved, origin, example.id]);
  useEffect(() => {
    if (notes.length) {
      const timer = setTimeout(() => queue((items) => items.slice(1)), 3200);
      return () => clearTimeout(timer);
    }
  }, [notes]);
  function pick(v: FieldResult) {
    select(v.key);
    go(v.page);
    region(false);
  }
  function edit() {
    change(value(record, f) ?? "");
    explain("");
    warn("");
    open("edit");
  }
  function commit(defer = false, absent = false) {
    if (!why.trim() || (!defer && !absent && !draft.trim())) {
      warn(t("Add a value and a reason.", "मान और कारण दर्ज करें।"));
      return;
    }
    if (
      !defer &&
      !absent &&
      amountKeys.includes(f.key) &&
      pennies(draft) === null
    ) {
      warn(t("Use a valid amount, up to two decimals.", "सही राशि दर्ज करें।"));
      return;
    }
    const next = revise(record, f, draft, why, defer, absent);
    update(next);
    save(true);
    open(null);
    if (filter) {
      const first = all.find((v) => pending(next, v));
      if (first) pick(first);
      else show(false);
    }
    toast(
      defer
        ? t("Deferred for another look", "बाद के लिए रखा")
        : t("Review updated", "समीक्षा बदली गई"),
    );
  }
  function download() {
    const next = { ...record, approved: record.history.length };
    const blob = new Blob([dataFile(next, format)], {
      type: format === "csv" ? "text/csv;charset=utf-8" : "application/json",
    });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "lekhaguard-reviewed-" + origin + "." + format;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    update(next);
    open(null);
    toast(t("Export approved · Download started", "निर्यात स्वीकृत · डाउनलोड शुरू"));
  }
  function toggle() {
    const flip = () => {
      theme(!dark);
      localStorage.setItem("lg-theme", dark ? "light" : "dark");
    };
    if (
      document.startViewTransition &&
      !matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      document.startViewTransition(flip);
    else flip();
  }
  const pages = example.images?.length ?? 1;
  const statuses = (row: FieldResult) =>
    last(record, row.key)?.action === "defer"
      ? t("Deferred", "स्थगित")
      : last(record, row.key)
        ? t("Reviewed", "जाँचा")
        : row.status === "abstain"
          ? t("Abstain", "अनुत्तरित")
          : row.status === "review"
            ? t("Review", "जाँचें")
            : t("Accept", "स्वीकार");
  const approved = record.approved === record.history.length;
  const windowTitle = evaluation
    ? t("Evaluation", "मूल्यांकन")
    : t("Workspace", "कार्यस्थल");
  return (
    <MotionConfig reducedMotion="user">
      <div
        className="shell"
        onKeyDown={(e) => {
          if (modal || evaluation || e.altKey || e.metaKey || e.ctrlKey) return;
          if (e.key === "e") edit();
          if (["j", "k"].includes(e.key) && list.length)
            pick(
              list[
                (list.indexOf(f) + (e.key === "j" ? 1 : -1) + list.length) %
                  list.length
              ],
            );
        }}
      >
        <header>
          <div className="wrap top">
            <Link className="brand" href="/demo">
              <img width="35" height="35" src="/icon.svg" alt="" />
              LekhaGuard
            </Link>
            <nav aria-label={windowTitle}>
              {[
                ["/demo", t("Workspace", "कार्यस्थल")],
                ["/evaluation", t("Evaluation", "मूल्यांकन")],
              ].map(([url, name], i) => (
                <Link
                  key={url}
                  className={i === Number(evaluation) ? "current" : ""}
                  href={url}
                >
                  {name}
                </Link>
              ))}
            </nav>
            <div className="tools">
              <button
                onClick={() => {
                  language(!hi);
                  localStorage.setItem("lg-language", hi ? "en" : "hi");
                }}
              >
                <Languages />
                {hi ? "EN" : "हिं"}
              </button>
              <button title={t("Theme", "थीम")} onClick={toggle}>
                {dark ? <Sun /> : <Moon />}
              </button>
              <button title={t("Help", "सहायता")} onClick={() => open("help")}>
                <CircleHelp />
              </button>
              <span className="separator" />
              <button className="btn primary" onClick={() => open("upload")}>
                <Plus />
                {t("Upload", "अपलोड")}
              </button>
            </div>
          </div>
        </header>
        {evaluation ? (
          <Evaluation t={t} />
        ) : (
          <main className="wrap">
            <div className="heading">
              <div>
                <div className="crumb">
                  <button onClick={() => open("inbox")}>
                    <FolderOpen />
                    {t("Inbox", "इनबॉक्स")}
                    <ChevronDown size={14} />
                  </button>
                  <span>/</span>
                  <span>{example.title}</span>
                </div>
                <div className="headline">
                  <h1>{t("Invoice review", "बिल समीक्षा")}</h1>
                  <span className="fixture">
                    <Layers />
                    {smoke
                      ? t(
                          "Recorded smoke · abstained",
                          "रिकॉर्डेड जाँच · उत्तर नहीं",
                        )
                      : fixture || origin === "live"
                        ? synthetic
                        : synthetic + " · " + record.machine.provenance.arm}
                  </span>
                </div>
              </div>
              <div className="actions">
                <button className="quiet" onClick={() => open("history")}>
                  {saved && modal !== "edit" ? <CircleCheck /> : <Clock3 />}
                  {modal === "edit"
                    ? t("Unsaved", "सहेजा नहीं")
                    : saved
                      ? t("Saved in tab", "टैब में सहेजा")
                      : t("Unsaved", "सहेजा नहीं")}
                </button>
                {origin === "live" && (
                  <button title="Delete" onClick={() => open("delete")}>
                    <Trash2 />
                  </button>
                )}
                <button className="btn export" onClick={() => open("export")}>
                  <Download />
                  {t("Export", "निर्यात")}
                  <ChevronDown size={15} />
                </button>
              </div>
            </div>
            <section className="columns">
              <article className="card viewer">
                <div className="bar">
                  <h2>
                    <FileText />
                    {t("Source document", "मूल दस्तावेज़")}
                  </h2>
                  <div className="tools">
                    <button
                      title="Zoom out"
                      disabled={zoom <= 70}
                      onClick={() => scale(zoom - 15)}
                    >
                      <Minus />
                    </button>
                    <button className="nums" onClick={() => scale(100)}>
                      {zoom}%
                    </button>
                    <button
                      title="Zoom in"
                      disabled={zoom >= 220}
                      onClick={() => scale(zoom + 15)}
                    >
                      <Plus />
                    </button>
                    <span className="separator" />
                    <button
                      title="Full screen"
                      onClick={() =>
                        document.fullscreenElement
                          ? document.exitFullscreen()
                          : preview.current?.requestFullscreen()
                      }
                    >
                      <Maximize />
                    </button>
                  </div>
                </div>
                <div ref={preview} className="preview">
                  <div className="sheet" style={{ width: zoom + "%" }}>
                    {fixture ? (
                      <Paper
                        number={example.title}
                        active={f.key}
                        hidden={example.id === "fixture2"}
                        problem={problem}
                      />
                    ) : (
                      <img
                        src={example.images?.[page - 1]}
                        alt={t("Rendered page", "पृष्ठ")}
                        className={crop && readArea ? "loading-page" : ""}
                        ref={(im) => {
                          // An image can finish loading before React hydrates the page.
                          if (im?.complete)
                            im.dispatchEvent(
                              new Event(im.naturalWidth ? "load" : "error"),
                            );
                        }}
                        onError={(e) => {
                          e.currentTarget.className = "";
                          e.currentTarget.alt = t(
                            "Page unavailable. Reopen the source.",
                            "पृष्ठ उपलब्ध नहीं है।",
                          );
                        }}
                        onLoad={(e) => {
                          e.currentTarget.className = "";
                          const im = e.currentTarget;
                          if (crop && readArea) {
                            const [x, y, x2, y2] = readArea;
                            im.style.clipPath =
                              "inset(" +
                              [
                                y / im.naturalHeight,
                                1 - x2 / im.naturalWidth,
                                1 - y2 / im.naturalHeight,
                                x / im.naturalWidth,
                              ]
                                .map((v) => v * 100 + "%")
                                .join(" ") +
                              ")";
                          }
                        }}
                        key={
                          example.id + ":" + page + ":" + crop + ":" + active
                        }
                      />
                    )}
                  </div>
                </div>
                <div className="foot">
                  <span>
                    <ScanLine />
                    {fixture
                      ? t("Synthetic sample", "कृत्रिम नमूना")
                      : t("Rendered page", "पृष्ठ")}
                  </span>
                  <div className="tools">
                    <button
                      disabled={page === 1}
                      aria-label="Previous page"
                      onClick={() => {
                        region(false);
                        go(page - 1);
                      }}
                    >
                      <ChevronLeft />
                    </button>
                    {page} / {pages}
                    <button
                      disabled={page === pages}
                      aria-label="Next page"
                      onClick={() => {
                        region(false);
                        go(page + 1);
                      }}
                    >
                      <ChevronRight />
                    </button>
                  </div>
                </div>
              </article>
              <article className="card details">
                <div className="bar">
                  <h2>
                    <ScanLine />
                    {t("Extracted fields", "निकाले गए फ़ील्ड")}
                  </h2>
                  <div className="switch">
                    {[false, true].map((b) => (
                      <button
                        key={String(b)}
                        aria-pressed={filter === b}
                        onClick={() => {
                          show(b);
                          if (b) {
                            const item = all.find((v) => pending(record, v));
                            if (item) pick(item);
                          }
                        }}
                      >
                        {filter === b && (
                          <motion.span layoutId="filter" className="track" />
                        )}
                        <span>
                          {b ? t("Review", "जाँचें") : t("All", "सभी")}{" "}
                          {b ? count : all.length}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
                <div className="tablehead row">
                  <span>{t("Field", "फ़ील्ड")}</span>
                  <span>{t("Value", "मान")}</span>
                  <span>{t("Decision", "निर्णय")}</span>
                </div>
                {list.map((row) => (
                  <button
                    key={row.key}
                    className={
                      "row data " +
                      (f === row ? "chosen " : "") +
                      (pending(record, row) ? "issue" : "")
                    }
                    aria-pressed={f === row}
                    onClick={() => pick(row)}
                  >
                    <span>{label(row)}</span>
                    <strong>{fmt(row)}</strong>
                    <span
                      className={
                        "pill " +
                        (pending(record, row)
                          ? row.status === "abstain"
                            ? "red"
                            : "amber"
                          : "")
                      }
                    >
                      {pending(record, row) ? (
                        <TriangleAlert />
                      ) : (
                        <CircleCheck />
                      )}
                      {statuses(row)}
                    </span>
                  </button>
                ))}
                {!list.length ? (
                  <p className="empty">
                    {t("All fields resolved.", "सभी फ़ील्ड जाँचे गए।")}
                  </p>
                ) : (
                  <div className={"evidence " + (problem ? "attention" : "")}>
                    <div className="line">
                      <h3>
                        {problem ? <TriangleAlert /> : <CircleCheck />}
                        {fixture && problem && f.key === "total"
                          ? t("Check the grand total", "कुल राशि जाँचें")
                          : label(f)}
                      </h3>
                      <small>
                        {t("Page", "पृष्ठ")} {f.page}
                      </small>
                    </div>
                    <p>
                      {last(record, f.key)?.reason ??
                        (fixture && problem && f.key === "total"
                          ? t(
                              "The selected amount matches cash tendered. Check the printed grand total.",
                              "चुनी राशि नकद भुगतान से मेल खाती है। छपी कुल राशि जाँचें।",
                            )
                          : reason(f, t))}
                    </p>
                    <div className="quote">
                      {f.evidence
                        ? fixture
                          ? f.evidence
                          : t("Model claim · ", "मॉडल का दावा · ") + f.evidence
                        : smoke
                          ? t(
                              "Patram marked this field unclear.",
                              "Patram ने इसे अस्पष्ट बताया।",
                            )
                          : t("No readable evidence", "प्रमाण उपलब्ध नहीं")}
                    </div>
                    <div className="line">
                      <button
                        className="subtle"
                        onClick={() => {
                          if (readArea) {
                            go(f.page);
                            region(!crop);
                          } else {
                            open("history");
                          }
                        }}
                      >
                        {readArea
                          ? crop
                            ? t("Show page", "पृष्ठ")
                            : t("Show reread area", "दोबारा पढ़ा क्षेत्र")
                          : t("View details", "विवरण देखें")}
                        <ChevronRight />
                      </button>
                      <button className="btn primary" onClick={edit}>
                        <Pencil />
                        {problem
                          ? t("Review value", "मान जाँचें")
                          : t("Edit value", "मान बदलें")}
                      </button>
                    </div>
                  </div>
                )}
                <div className="summary" aria-live="polite">
                  <span>
                    {check === "pass" ? <ShieldCheck /> : <Info />}
                    {check === "fail"
                      ? t("Amounts don’t balance", "राशि का मिलान नहीं")
                      : check === "unknown"
                        ? t("Arithmetic unavailable", "गणना उपलब्ध नहीं")
                        : t("Amounts balance", "राशि सही है")}
                  </span>
                  <span>
                    {count
                      ? count +
                        t(" to review", " शेष") +
                        (requiredLeft
                          ? " · " + requiredLeft + t(" required", " अनिवार्य")
                          : "")
                      : t("Ready to export", "निर्यात के लिए तैयार")}
                  </span>
                </div>
              </article>
            </section>
            <footer>
              <span>
                {fixture
                  ? t(
                      "Illustrative values only · No model run · Excluded from evaluation",
                      "केवल उदाहरण · मॉडल नहीं चलाया · मूल्यांकन से बाहर",
                    )
                  : smoke
                    ? t(
                        "Earlier smoke · Excluded from evaluation",
                        "केवल विकास जाँच · मूल्यांकन से बाहर",
                      )
                    : origin === "recorded"
                      ? t(
                          "Development invoice · Revisions stay separate from model scores",
                          "विकास बिल · संशोधन मॉडल के स्कोर से अलग हैं",
                        )
                      : synthetic}
              </span>
              <button onClick={() => open("diagnostics")}>
                <span className={ready ? "dot up" : "dot"} />
                {ready
                  ? t("Reader configured", "पाठक कॉन्फ़िगर है")
                  : t("Live reading unavailable", "लाइव पठन उपलब्ध नहीं")}
              </button>
            </footer>
          </main>
        )}
        {modal && (
          <Modal title={titles[modal]} close={() => open(null)}>
            {modal === "inbox" && (
              <div className="stack">
                {[...(live ? [live] : []), ...examples].map((x) => (
                  <button
                    className="option"
                    key={x.id}
                    onClick={() => switchTo(x)}
                  >
                    <FileText />
                    <span>
                      {x.title}
                      <small>
                        {x.result.provenance.origin === "fixture"
                          ? t("Engineering fixture", "परीक्षण नमूना") +
                            " · " +
                            x.subtitle
                          : x.subtitle}
                      </small>
                    </span>
                    <ChevronRight />
                  </button>
                ))}
              </div>
            )}
            {modal === "upload" && (
              <Upload
                t={t}
                done={(ex) => {
                  keep(ex);
                  switchTo(ex);
                }}
              />
            )}
            {modal === "edit" && (
              <form
                className="stack"
                onSubmit={(e) => {
                  e.preventDefault();
                  commit();
                }}
              >
                <div className="quote">{f.evidence || reason(f, t)}</div>
                <label>
                  {t("Reviewed value", "जाँचा गया मान")}
                  <input
                    autoFocus
                    value={draft}
                    onChange={(e) => change(e.target.value)}
                    maxLength={180}
                  />
                </label>
                {f.alternatives.length > 1 && (
                  <div className="choices">
                    {f.alternatives.map((a) => (
                      <button
                        type="button"
                        className="btn"
                        key={a}
                        onClick={() => change(a)}
                      >
                        {a}
                      </button>
                    ))}
                  </div>
                )}
                <label>
                  {t("Reason", "कारण")}
                  <input
                    placeholder={t("What did you check?", "आपने क्या जाँचा?")}
                    value={why}
                    maxLength={220}
                    onChange={(e) => explain(e.target.value)}
                  />
                </label>
                <button
                  type="button"
                  className="subtle"
                  onClick={() =>
                    explain(
                      t(
                        "Verified against printed label",
                        "छपे लेबल से मिलान किया",
                      ),
                    )
                  }
                >
                  {t("Verified against printed label", "छपे लेबल से मिलान किया")}
                  <Plus />
                </button>
                {!record.machine.required.includes(f.key) && (
                  <button
                    type="button"
                    className="btn"
                    onClick={() => commit(false, true)}
                  >
                    {t("Mark as not printed", "छपा नहीं है")}
                  </button>
                )}
                {error && <p role="alert">{error}</p>}
                <div className="line">
                  <button type="button" onClick={() => commit(true)}>
                    {t("Defer", "बाद में")}
                  </button>
                  <button className="btn primary">
                    <Check />
                    {t("Save review", "सहेजें")}
                  </button>
                </div>
              </form>
            )}
            {modal === "export" && (
              <div className="stack">
                {count ? (
                  <>
                    <p>
                      {t(
                        "Resolve every flagged or deferred value before exporting.",
                        "निर्यात से पहले सभी लंबित मान जाँचें।",
                      )}
                    </p>
                    <button
                      className="btn primary"
                      onClick={() => {
                        show(true);
                        pick(all.find((v) => pending(record, v))!);
                        open(null);
                      }}
                    >
                      {t("Review fields", "फ़ील्ड जाँचें")}
                      <ArrowRight />
                    </button>
                  </>
                ) : (
                  <>
                    <p>
                      {synthetic} · {record.history.length}{" "}
                      {t("revisions", "संशोधन")}
                    </p>
                    {check !== "pass" && (
                      <p className="notice">
                        {t(
                          "Arithmetic unresolved. Export preserves printed values.",
                          "गणना अधूरी है। छपे मान निर्यात होंगे।",
                        )}
                      </p>
                    )}
                    <div className="choices">
                      {(["csv", "json"] as const).map((x) => (
                        <button
                          className="btn"
                          key={x}
                          aria-pressed={format === x}
                          onClick={() => as(x)}
                        >
                          {x === "csv" ? <FileSpreadsheet /> : <FileJson2 />}
                          {x.toUpperCase()}
                        </button>
                      ))}
                    </div>
                    <p>
                      {t(
                        "CSV includes reviewed and original values. JSON adds source evidence and history.",
                        "CSV में मूल और जाँचे मान। JSON में प्रमाण और इतिहास भी।",
                      )}
                    </p>
                    <button className="btn primary" onClick={download}>
                      <Download />
                      {approved
                        ? t("Download", "डाउनलोड")
                        : t("Approve & download", "स्वीकृत कर डाउनलोड करें")}
                    </button>
                  </>
                )}
              </div>
            )}
            {modal === "history" && (
              <div className="stack">
                <p>
                  {label(f)} · {f.raw ?? "—"} · {statuses(f)}
                </p>
                <p>
                  {reason(f, t)} {f.limitations}
                </p>
                {!fixture && (
                  <small>
                    {f.reads} {t("reads", "पठन")} ·{" "}
                    {t("Risk rank", "जोखिम क्रम")} {f.risk}
                    {record.machine.reads.map((r, i) =>
                      r.targets.includes(f.key) ? (
                        <span className="read-detail" key={i}>
                          {i === f.primary_read
                            ? t("Chosen source", "चुना हुआ स्रोत")
                            : t("Other observation", "अन्य पठन")}{" "}
                          · {t("Page", "पृष्ठ")} {r.page} ·{" "}
                          {r.region === "margin_trim"
                            ? t("Margin trim", "किनारे हटाए")
                            : r.region?.replaceAll("_", " ")}{" "}
                          {r.crop?.join(", ")} ·{" "}
                          {r.answer?.fields[f.key]?.ambiguous
                            ? t("Unclear", "अस्पष्ट")
                            : (r.answer?.fields[f.key]?.value ??
                              r.error ??
                              "—")}
                        </span>
                      ) : null,
                    )}
                  </small>
                )}
                <p>
                  {approved
                    ? t("Approved for export", "निर्यात स्वीकृत")
                    : t("Export not approved", "निर्यात अस्वीकृत")}
                </p>
                {record.history.map((h, i) => (
                  <div key={i} className="quote">
                    {fields[h.key]?.[hi ? 1 : 0]} · {h.value ?? "—"}
                    <small>
                      {h.reason} · {h.at}
                    </small>
                  </div>
                ))}
                {fixture && (
                  <button
                    className="btn"
                    onClick={() => {
                      update(fresh(example));
                      open(null);
                      show(false);
                    }}
                  >
                    <RotateCcw />
                    {t("Reset example", "उदाहरण रीसेट करें")}
                  </button>
                )}
              </div>
            )}
            {modal === "help" && (
              <div className="stack">
                <p>
                  {t(
                    "Choose a document in Inbox. Select a row, compare its printed label, then review or defer. Changes clear export approval. Use J / K to move and E to edit while a workspace control has focus.",
                    "इनबॉक्स से बिल चुनें। पंक्ति और छपे लेबल का मिलान करें, फिर मान जाँचें या स्थगित करें। बदलाव पर निर्यात फिर स्वीकृत करें। J / K से चलें, E से बदलें।",
                  )}
                </p>
                <p>
                  {t(
                    "Sample highlights are illustrative. Live evidence can only show a page or an actual read band. Review edits stay in this tab.",
                    "नमूने में हाइलाइट उदाहरण हैं। लाइव प्रमाण में पृष्ठ या पढ़ा क्षेत्र दिखेगा। बदलाव इसी टैब में रहते हैं।",
                  )}
                </p>
                <button className="btn" onClick={() => open("diagnostics")}>
                  <Settings2 />
                  {titles.diagnostics}
                </button>
              </div>
            )}
            {modal === "diagnostics" && (
              <div className="stack">
                <p>
                  {ready
                    ? "Space + Supabase configured"
                    : "Space / Supabase unconfigured"}
                </p>
                <p>
                  {synthetic} · {record.machine.provenance.run_id}
                  {!fixture && (
                    <span className="read-detail">
                      {[
                        record.machine.provenance.arm,
                        record.machine.provenance.precision,
                        record.machine.provenance.policy_version,
                        record.machine.provenance.prompt_version,
                      ].join(" · ")}
                      <br />
                      Git · {record.machine.provenance.code_revision}
                      <br />
                      Patram · {record.machine.provenance.model_revision}
                    </span>
                  )}
                </p>
                <a
                  href="https://github.com/GauravSRC/lekhaguard-patram"
                  className="btn"
                >
                  GitHub <ExternalLink />
                </a>
              </div>
            )}
            {modal === "delete" && (
              <button
                className="btn"
                onClick={async () => {
                  try {
                    await erase(example.id);
                    liveRecords.current.delete(example.id);
                    keep(null);
                    switchTo(examples[0]);
                  } catch {
                    toast(t("Deletion failed", "हटाना विफल"));
                  }
                }}
              >
                {t("Delete permanently", "स्थायी रूप से हटाएँ")}
              </button>
            )}
          </Modal>
        )}
        {notes.length > 0 && (
          <motion.div
            className="toast"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            role="status"
          >
            {notes.map((msg, i) => (
              <div className="line" key={i}>
                {msg.includes("failed") || msg.includes("विफल") ? (
                  <TriangleAlert />
                ) : (
                  <Check />
                )}
                {msg}
              </div>
            ))}
          </motion.div>
        )}
      </div>
    </MotionConfig>
  );
}
