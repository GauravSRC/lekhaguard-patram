"use client";
import { useEffect, useRef, useState } from "react";
import { CloudUpload, Trash2, LoaderCircle } from "lucide-react";
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import Ajv from "ajv";
import schema from "./generated/result.json";
import type { Result } from "./generated/result";
import type { Example } from "./review";
const validate = new Ajv({ strict: false }).compile<Result>(schema);
const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
export const native = process.env.NEXT_PUBLIC_SPACE_URL;
const endpoint = process.env.NEXT_PUBLIC_SPACE_API;
export const ready = !!(endpoint && url && key);
export type T = (en: string, hi: string) => string;
let db: SupabaseClient | undefined;
function client() {
  return (db ??= createClient(url!, key!));
}
export async function erase(id: string) {
  const supa = client();
  const user = (await supa.auth.getUser()).data.user;
  if (!user) throw Error();
  const files = [
    "input",
    ...Array.from({ length: 5 }, (_, i) => i + 1 + ".png"),
  ].map((f) => user.id + "/" + id + "/" + f);
  const cancelled = await supa.rpc("cancel_own", { target: id });
  if (cancelled.error) throw Error();
  const res = await supa.storage.from("bills").remove(files);
  if (res.error) throw Error();
  const deleted = await supa.from("jobs").delete().eq("id", id);
  if (deleted.error) throw Error();
}
export function Upload({
  t,
  done,
}: {
  t: T;
  done: (example: Example) => void;
}) {
  const [state, set] = useState(""),
    [drag, lift] = useState(false),
    [id, track] = useState(""),
    [permitted, permit] = useState(false);
  const abort = useRef<AbortController | null>(null);
  useEffect(() => () => abort.current?.abort(), []);
  const busy = ["signing", "uploading", "queued", "running"].includes(state);
  async function submit(file: File) {
    if (busy || id || !permitted || !ready) return;
    if (
      file.size > 10000000 ||
      !file.size ||
      !["application/pdf", "image/jpeg", "image/png"].includes(file.type)
    ) {
      set("invalid");
      return;
    }
    const bytes = await file.arrayBuffer();
    const prefix = Array.from(new Uint8Array(bytes).slice(0, 8))
      .map((x) => x.toString(16).padStart(2, "0"))
      .join("");
    const sig: Record<string, string> = {
      "application/pdf": "255044462d",
      "image/jpeg": "ffd8ff",
      "image/png": "89504e470d0a1a0a",
    };
    if (!prefix.startsWith(sig[file.type])) {
      set("invalid");
      return;
    }
    set("signing");
    const controller = new AbortController();
    abort.current = controller;
    try {
      const supa = client();
      const user =
        (await supa.auth.getSession()).data.session?.user ??
        (await supa.auth.signInAnonymously()).data.user;
      if (!user) throw Error();
      const digest = Array.from(
        new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
      )
        .map((v) => v.toString(16).padStart(2, "0"))
        .join("");
      const { data: job, error } = await supa
        .from("jobs")
        .insert({ input_hash: digest, mime: file.type })
        .select("id")
        .single();
      if (error || !job) throw Error();
      track(job.id);
      set("uploading");
      const path = user.id + "/" + job.id + "/";
      const storage = supa.storage.from("bills");
      const upload = await storage.upload(path + "input", file, {
        contentType: file.type,
      });
      if (upload.error) throw Error();
      if (controller.signal.aborted) return;
      set("queued");
      const submitted = await fetch(endpoint + "/gradio_api/call/process", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ data: [job.id] }),
        signal: controller.signal,
      });
      if (!submitted.ok || !(await submitted.json()).event_id) throw Error();
      for (let i = 0; i < 120 && !controller.signal.aborted; i++) {
        await new Promise((r) => setTimeout(r, 2500));
        const { data } = await supa
          .from("jobs")
          .select("state,result,pages")
          .eq("id", job.id)
          .single();
        if (!data) throw Error();
        if (["failed", "cancelled", "unavailable"].includes(data.state)) {
          set(data.state);
          return;
        }
        if (data.state !== "completed") {
          set(data.state);
          continue;
        }
        const result: unknown = data.result;
        if (
          !validate(result) ||
          result.input_sha256 !== digest ||
          result.provenance.origin !== "live" ||
          data.pages < 1 ||
          data.pages > 1
        )
          throw Error();
        const images = await Promise.all(
          Array.from({ length: data.pages }, async (_, i) => {
            const { data: signed } = await storage.createSignedUrl(
              path + (i + 1) + ".png",
              900,
            );
            if (!signed) throw Error();
            return signed.signedUrl;
          }),
        );
        if (!controller.signal.aborted)
          done({
            id: job.id,
            title: t("New invoice", "नया बिल"),
            subtitle: "Live",
            result,
            images,
          });
        return;
      }
      set("unavailable");
    } catch {
      if (!controller.signal.aborted) set("failed");
    }
  }
  const messages: Record<string, string> = {
    signing: t("Opening a guest session", "अतिथि सत्र खुल रहा है"),
    uploading: t("Uploading", "अपलोड जारी है"),
    queued: t("In queue", "कतार में"),
    running: t("Reading pages", "पृष्ठ पढ़ रहे हैं"),
    invalid: t("Check file type and size.", "फ़ाइल और आकार जाँचें।"),
    failed: t(
      "Processing failed. Delete the upload and try again.",
      "प्रक्रिया विफल। अपलोड हटाकर पुनः प्रयास करें।",
    ),
    cancelled: t("Cancelled", "रद्द"),
    unavailable: t(
      "Processing unavailable or timed out.",
      "प्रक्रिया उपलब्ध नहीं है या समय समाप्त हुआ।",
    ),
  };
  return (
    <div className="stack">
      <p>
        {t(
          "Use only permitted synthetic or public documents. No real identity, bank or medical records.",
          "केवल कृत्रिम या सार्वजनिक दस्तावेज़ इस्तेमाल करें। वास्तविक पहचान, बैंक या स्वास्थ्य रिकॉर्ड न डालें।",
        )}
      </p>
      {!ready ? (
        <div className="notice">
          <strong>{t("Live reading unavailable", "लाइव पठन उपलब्ध नहीं")}</strong>
          <p>
            {t(
              "No file will be uploaded. You can explore the labeled examples in the workspace.",
              "कोई फ़ाइल अपलोड नहीं होगी। कार्यस्थल में उदाहरण देखें।",
            )}
          </p>
        </div>
      ) : (
        <>
          <label>
            <input
              type="checkbox"
              checked={permitted}
              onChange={(e) => permit(e.target.checked)}
            />{" "}
            {t(
              "I have permission to use this sample.",
              "मुझे इस नमूने की अनुमति है।",
            )}
          </label>
          <label
            className={"drop " + (drag ? "lift" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              lift(true);
            }}
            onDragLeave={() => lift(false)}
            onDrop={(e) => {
              e.preventDefault();
              lift(false);
              if (e.dataTransfer.files[0]) void submit(e.dataTransfer.files[0]);
            }}
          >
            <CloudUpload />
            {t("Drop here or select file", "फ़ाइल चुनें")}
            <input
              type="file"
              disabled={busy || !permitted || !!id}
              accept=".pdf,.jpg,.jpeg,.png"
              onChange={(e) => {
                if (e.target.files?.[0]) void submit(e.target.files[0]);
              }}
            />
          </label>
          <small>
            PDF / JPG / PNG · 10 MB ·{" "}
            {t("1 page · 24 h retention", "1 पृष्ठ · 24 घंटे")}
          </small>
          <div role="status">
            {busy && <LoaderCircle className="animate-spin" />}
            {messages[state]}
          </div>
          {id && (
            <button
              className="btn"
              onClick={async () => {
                if (confirm(t("Delete this upload?", "अपलोड हटाएँ?"))) {
                  abort.current?.abort();
                  try {
                    await erase(id);
                    track("");
                    set("cancelled");
                  } catch {
                    set("failed");
                  }
                }
              }}
            >
              <Trash2 />
              {t("Cancel and delete", "रद्द करके हटाएँ")}
            </button>
          )}
        </>
      )}
      <a href="/sample-invoice.png" className="btn" download>
        {t("Download a fictional invoice", "काल्पनिक बिल डाउनलोड करें")}
      </a>
      {native && (
        <p>
          {t(
            "The separate Space processes new files. Workspace examples remain recorded or illustrative.",
            "नयी फ़ाइलें अलग Space में पढ़ी जाती हैं। यहाँ केवल रिकॉर्ड और नमूने हैं।",
          )}
        </p>
      )}
      {native && (
        <a className="btn" href={native}>
          {t("Open native Space", "Space खोलें")}
        </a>
      )}
    </div>
  );
}
