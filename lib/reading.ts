import { percent, points } from "./format";
import type { Inputs } from "./scenario";

/** Sorudan anlaşılan ayarları kullanıcının denetleyebileceği cümleye çevirir. */
export function describe(changes: Partial<Inputs>): string {
  const { shock_bp, deposit_beta, card_beta, floating_securities, commercial_term } = changes;
  const parts = [
    shock_bp !== undefined && `faiz ${points(shock_bp / 100)}`,
    deposit_beta !== undefined && `mevduat faizi değişimin ${percent(deposit_beta * 100, 0)} kadarını izliyor`,
    card_beta !== undefined && `kart geliri değişimin ${percent(card_beta * 100, 0)} kadarını izliyor`,
    floating_securities !== undefined && `değişken faizli tahvil payı ${percent(floating_securities * 100, 0)}`,
    commercial_term !== undefined && `ticari krediler ${commercial_term} ayda yenileniyor`,
  ];
  return parts.filter(Boolean).join(", ");
}
