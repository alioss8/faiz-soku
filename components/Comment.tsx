"use client";

import { useEffect, useRef, useState } from "react";
import { fetchComment, type Inputs } from "@/lib/scenario";

type State = { status: "idle" | "loading" | "failed" } | { status: "done"; sentences: string[]; model: string | null };

export function Comment({ inputs }: { inputs: Inputs }) {
  const [state, setState] = useState<State>({ status: "idle" });
  const controller = useRef<AbortController | null>(null);

  useEffect(() => () => controller.current?.abort(), []);

  const ask = async () => {
    const request = new AbortController();
    controller.current = request;
    setState({ status: "loading" });
    try {
      const comment = await fetchComment(inputs, request.signal);
      setState({ status: "done", ...comment });
    } catch (error) {
      if (request.signal.aborted) return;
      console.error(error);
      setState({ status: "failed" });
    }
  };

  return (
    <section className="card">
      <div className="title-row">
        <h2>Bu sonuç ne anlatıyor?</h2>
        {state.status !== "done" && (
          <button type="button" onClick={ask} disabled={state.status === "loading"}>
            {state.status === "loading" ? "Yazıyor…" : "Yapay zekâya yorumlat"}
          </button>
        )}
      </div>
      <div aria-live="polite">
        {state.status === "done" && <p className="comment">{state.sentences.join(" ")}</p>}
        {state.status === "failed" && <p className="error">Yorum şu an yazılamadı. Biraz sonra tekrar dene.</p>}
      </div>
      <p className="note">
        {state.status === "done" && !state.model
          ? "Gemini şu an cevap vermedi, bu açıklamayı kod yazdı."
          : "Sayılar ve sebepler koddan geliyor, Gemini cümleleri yazıyor."}
      </p>
    </section>
  );
}
