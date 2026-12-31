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

async function get<T>(path: string, inputs: Inputs, signal?: AbortSignal): Promise<T> {
  const query = new URLSearchParams(Object.entries(inputs).map(([k, v]) => [k, String(v)]));
  const response = await fetch(`/api/py/${path}?${query}`, { signal });
  if (!response.ok) throw new Error(`API ${response.status} döndü`);
  return response.json();
}

export const fetchScenario = (inputs: Inputs, signal?: AbortSignal) => get<Scenario>("senaryo", inputs, signal);

export const fetchComment = (inputs: Inputs, signal?: AbortSignal) =>
  get<{ sentences: string[]; model: string | null }>("yorum", inputs, signal);
