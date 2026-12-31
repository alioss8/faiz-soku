import { pageview } from "@vercel/analytics";

/** Ziyaretçinin ne yaptığını sayfa görüntülemesi gibi sayar. Kimin yaptığı ve sorunun metni gitmez. */
export type Step = "surgu" | "soru/anlasildi" | "soru/anlasilmadi" | "soru/cevap-yok";

const counted = new Set<Step>();

export function count(step: Step) {
  const path = `/${step}`;
  pageview({ route: path, path });
}

/** Sürgü oynarken onlarca kez çağrılır, ziyaret başına bir kez sayılır. */
export function countOnce(step: Step) {
  if (counted.has(step)) return;
  counted.add(step);
  count(step);
}

const KEY = "sayma";

/** Adrese bir kez ?sayma ekleyen tarayıcı bir daha sayılmaz: kendi ziyaretlerimiz sonucu bozmasın. */
export function isIgnored(search: string, storage: Pick<Storage, "getItem" | "setItem">): boolean {
  if (new URLSearchParams(search).has(KEY)) storage.setItem(KEY, "1");
  return storage.getItem(KEY) !== null;
}
