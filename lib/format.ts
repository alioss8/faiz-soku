const number = (digits: number) =>
  new Intl.NumberFormat("tr-TR", { minimumFractionDigits: digits, maximumFractionDigits: digits });

/** Yuvarlanınca sıfır olan değerde "-0" ya da "+0" yazmaz. */
export function signed(value: number, digits = 0): string {
  const rounded = Number(value.toFixed(digits));
  if (rounded === 0) return number(0).format(0);
  return `${rounded > 0 ? "+" : "−"}${number(digits).format(Math.abs(rounded))}`;
}

export const plain = (value: number, digits = 0) => number(digits).format(value);

export const percent = (value: number, digits = 1) => `%${plain(value, digits)}`;

const MONTHS = [
  "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
  "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
];

/** "2026-11" → "Kasım 2026" */
export function periodName(period: string): string {
  const [year, month] = period.split("-");
  return `${MONTHS[Number(month) - 1]} ${year}`;
}
