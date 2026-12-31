"use client";

import { type FormEvent, useState } from "react";
import { describe } from "@/lib/reading";
import { type Inputs, QuestionError, type Reading, readQuestion } from "@/lib/scenario";
import { count } from "@/lib/stats";

const EXAMPLES = [
  "Faiz 5 puan düşse ama mevduat faizi yarısı kadar inse?",
  "Faiz 36'dan 30'a inerse ne olur?",
  "Faiz 3 puan artsa, ticari krediler 1 ayda yenilense?",
];

type State = { status: "idle" | "loading" } | { status: "failed"; message: string } | ({ status: "done" } & Reading);

type Props = { shockBp: number; onRead: (changes: Partial<Inputs>) => void };

export function Ask({ shockBp, onRead }: Props) {
  const [question, setQuestion] = useState("");
  const [state, setState] = useState<State>({ status: "idle" });
  const loading = state.status === "loading";

  const ask = async (text: string) => {
    if (loading) return;
    setQuestion(text);
    setState({ status: "loading" });
    try {
      const reading = await readQuestion(text, shockBp);
      onRead(reading.changes);
      setState({ status: "done", ...reading });
      count("soru/anlasildi");
    } catch (error) {
      const known = error instanceof QuestionError;
      setState({ status: "failed", message: known ? error.message : "Soru okunamadı. Sürgüleri kullanabilirsin." });
      count(known && error.unclear ? "soru/anlasilmadi" : "soru/cevap-yok");
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    ask(question);
  };

  return (
    <section className="card">
      <form className="ask" onSubmit={submit}>
        <label htmlFor="question">Sorunu yaz</label>
        <input
          id="question"
          type="text"
          value={question}
          minLength={3}
          maxLength={300}
          required
          placeholder={EXAMPLES[0]}
          onChange={(event) => setQuestion(event.target.value)}
        />
        <button type="submit" disabled={loading}>
          {loading ? "Okuyor…" : "Hesapla"}
        </button>
      </form>
      <div className="presets">
        {EXAMPLES.map((example) => (
          <button key={example} type="button" disabled={loading} onClick={() => ask(example)}>
            {example}
          </button>
        ))}
      </div>
      <div aria-live="polite">
        {state.status === "done" && (
          <p>
            <strong>Şunu anladım:</strong> {describe(state.changes)}. Diğer ayarlar ekrandaki gibi kaldı.
            {state.partial && " Sorunun bir kısmı bu modelde yok, onu hesaba katamadım."}
          </p>
        )}
        {state.status === "failed" && <p className="error">{state.message}</p>}
      </div>
      <p className="note">
        Gemini sorunu sürgü ayarlarına çeviriyor, hesabı kod yapıyor. Yanlış anladıysa sürgülerden düzelt. Yazdığın soru
        Google'a gider, kişisel bilgi yazma.
      </p>
    </section>
  );
}
