import { bar, domain } from "@/lib/chart";
import { plain, signed } from "@/lib/format";
import type { ScenarioItem } from "@/lib/scenario";

export function ItemBars({ items }: { items: ScenarioItem[] }) {
  // Sıra sabit: sürgü oynarken satırlar yer değiştirmesin. Vadesiz mevduat hiç etkilenmediği için yalnızca tabloda.
  const rows = items.filter((item) => item.name !== "Vadesiz mevduat");
  const range = domain(rows.map((r) => r.impact));
  return (
    <ul className="bars">
      {rows.map(({ name, side, amount, impact }) => {
        const { start, size, zero } = bar(impact, range);
        const tip = `${name} (${side}): ${plain(amount)} milyar TL tutar, etkisi ${signed(impact, 1)} milyar TL`;
        return (
          <li key={name} data-tip={tip} tabIndex={0} aria-label={tip}>
            <span className="bar-name">{name}</span>
            <span className="bar-track">
              <span className="bar-zero" style={{ left: `${zero}%` }} />
              <span
                className={impact < 0 ? "bar negative" : "bar positive"}
                style={{ left: `${start}%`, width: `${size}%` }}
              />
            </span>
            <span className="bar-value">{signed(impact)}</span>
          </li>
        );
      })}
    </ul>
  );
}
