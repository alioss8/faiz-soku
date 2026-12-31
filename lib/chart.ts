/** Eksende sıfırın yeri ve çubukların yüzde olarak konumu. Sıfır her zaman görünür. */
export function domain(values: number[]): { min: number; max: number } {
  const min = Math.min(0, ...values);
  const max = Math.max(0, ...values);
  return min === max ? { min: -1, max: 1 } : { min, max };
}

export function bar(value: number, { min, max }: { min: number; max: number }) {
  const at = (v: number) => ((v - min) / (max - min)) * 100;
  return { start: at(Math.min(0, value)), size: Math.abs(at(value) - at(0)), zero: at(0) };
}
