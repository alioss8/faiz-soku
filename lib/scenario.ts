export type ScenarioItem = { name: string; side: "varlık" | "borç"; amount: number; impact: number };

export type Scenario = {
  period: string;
  shock_bp: number;
  base: number;
  shocked: number;
  change: number;
  base_nim: number;
  shocked_nim: number;
  monthly_change: number[];
  items: ScenarioItem[];
  sensitive_ratio: number;
  reported_sensitive_ratio: number;
  reported: number;
  explanation: string[];
};

export type Inputs = {
  shock_bp: number;
  deposit_beta: number;
  card_beta: number;
  floating_securities: number;
  commercial_term: number;
};

/** Piyasa Katılımcıları Anketi, Kasım 2026: politika faizi %36, 12 ay sonrası için beklenti %28,9. */
export const MARKET_EXPECTATION_BP = -700;

/** Varsayımların başlangıç değerleri faizsoku/bank.py'deki `Assumptions` ile aynı. */
export const DEFAULTS: Inputs = {
  shock_bp: MARKET_EXPECTATION_BP,
  deposit_beta: 1,
  card_beta: 0.06,
  floating_securities: 0.35,
  commercial_term: 6,
};

export async function fetchScenario(inputs: Inputs, signal?: AbortSignal): Promise<Scenario> {
  const query = new URLSearchParams(Object.entries(inputs).map(([k, v]) => [k, String(v)]));
  const response = await fetch(`/api/py/senaryo?${query}`, { signal });
  if (!response.ok) throw new Error(`API ${response.status} döndü`);
  return response.json();
}

export type Reading = { changes: Partial<Inputs>; partial: boolean };

/** Metni kullanıcıya gösterilir. `unclear`: sorun soruda. Değilse model cevap vermemiştir. */
export class QuestionError extends Error {
  constructor(
    message: string,
    readonly unclear: boolean,
  ) {
    super(message);
  }
}

/** Soru okunamazsa QuestionError fırlatır. */
export async function readQuestion(question: string, shock_bp: number): Promise<Reading> {
  const query = new URLSearchParams({ question: question.trim(), shock_bp: String(shock_bp) });
  const response = await fetch(`/api/py/soru?${query}`);
  const body = await response.json();
  if (!response.ok) {
    const message = typeof body.detail === "string" ? body.detail : "Soruyu 3 ile 300 harf arasında yaz.";
    throw new QuestionError(message, response.status < 500);
  }
  return body;
}
