"use client";

import { useEffect, useState } from "react";
import { Ask } from "@/components/Ask";
import { ItemBars } from "@/components/ItemBars";
import { MonthlyColumns } from "@/components/MonthlyColumns";
import { Slider } from "@/components/Slider";
import { percent, periodName, plain, points, signed } from "@/lib/format";
import { countOnce } from "@/lib/stats";
import { DEFAULTS, fetchScenario, type Inputs, MARKET_EXPECTATION_BP, type Scenario } from "@/lib/scenario";

const PRESETS = [
  { label: "Piyasa beklentisi: −7", bp: MARKET_EXPECTATION_BP },
  { label: "−2", bp: -200 },
  { label: "+2", bp: 200 },
  { label: "+5", bp: 500 },
];

const DELAY = 120; // sürgü oynarken her adımda istek atmamak için, ms

export function Simulator() {
  const [inputs, setInputs] = useState<Inputs>(DEFAULTS);
  const [result, setResult] = useState<Scenario | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      fetchScenario(inputs, controller.signal)
        .then((r) => {
          setResult(r);
          setFailed(false);
        })
        .catch((error: unknown) => {
          if (!controller.signal.aborted) {
            console.error(error);
            setFailed(true);
          }
        });
    }, DELAY);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [inputs]);

  const set = (key: keyof Inputs) => (value: number) => {
    countOnce("surgu");
    setInputs((old) => ({ ...old, [key]: value }));
  };
  const touched = (Object.keys(DEFAULTS) as (keyof Inputs)[]).some(
    (key) => key !== "shock_bp" && inputs[key] !== DEFAULTS[key],
  );

  return (
    <main>
      <header>
        <h1>Faiz değişirse bankaların net faiz geliri ne olur?</h1>
        <p>
          Türkiye'deki yabancı sermayeli mevduat bankalarının toplamı, TL taraf
          {result && `, ${periodName(result.period)}`}. Veri:{" "}
          <a href="https://www.bddk.org.tr/BultenAylik/">BDDK Aylık Bülten</a>
        </p>
      </header>

      <Ask
        shockBp={inputs.shock_bp}
        onRead={(changes) => setInputs((old) => ({ ...old, ...changes }))}
      />

      <section className="card shock" aria-label="Senaryo">
        <div className="shock-control">
          <Slider
            label="Faiz değişimi"
            value={inputs.shock_bp / 100}
            min={-15}
            max={15}
            step={0.5}
            format={points}
            onChange={(v) => set("shock_bp")(Math.round(v * 100))}
            large
          />
          <div className="presets">
            {PRESETS.map(({ label, bp }) => (
              <button
                key={bp}
                type="button"
                aria-pressed={inputs.shock_bp === bp}
                onClick={() => set("shock_bp")(bp)}
              >
                {label}
              </button>
            ))}
          </div>
          <p className="note">
            Faiz ilk gün, bütün vadelerde aynı miktarda oynar ve orada kalır. Piyasa beklentisi, Merkez Bankası'nın
            Kasım 2026 anketinden: politika faizi bugün %36, 12 ay sonrası için beklenti %28,9.
          </p>
        </div>

        <div className="answer" aria-live="polite">
          {result ? (
            <>
              <p className="answer-label">İlk 12 ayda net faiz gelirine etkisi</p>
              <p className="answer-value">
                {signed(result.change)} <span>milyar TL</span>
              </p>
              <p className="answer-detail">
                {plain(result.base)} → {plain(result.shocked)} milyar TL
                {result.change !== 0 &&
                  ` (${percent(Math.abs(result.change / result.base) * 100)} ${result.change > 0 ? "artış" : "azalış"})`}
              </p>
              <p className="answer-detail">
                Net faiz marjı {percent(result.base_nim, 2)} → {percent(result.shocked_nim, 2)}
              </p>
            </>
          ) : (
            <p className="answer-label">Hesaplanıyor…</p>
          )}
          {failed && (
            <p className="error" role="alert">
              Hesap yapılamadı, ekrandaki sayılar bir önceki senaryoya ait olabilir. Sayfayı yenileyip tekrar dene.
            </p>
          )}
        </div>
      </section>

      {result && result.explanation.length > 0 && (
        <section className="card">
          <h2>Neden böyle?</h2>
          <ul>
            {result.explanation.map((sentence) => (
              <li key={sentence}>{sentence}</li>
            ))}
          </ul>
        </section>
      )}

      {result && (
        <div className="charts">
          <section className="card">
            <h2>Etki hangi kalemden geliyor?</h2>
            <p className="note">Net faiz gelirine katkı, milyar TL. Büyüklüğünü görmek için üstüne gel ya da dokun.</p>
            <ItemBars items={result.items} />
          </section>
          <section className="card">
            <h2>Etki aylara nasıl yayılıyor?</h2>
            <p className="note">Aylık net faiz gelirindeki değişim, milyar TL.</p>
            <MonthlyColumns values={result.monthly_change} />
          </section>
        </div>
      )}

      <section className="card">
        <div className="title-row">
          <h2>Varsayımlar</h2>
          {touched && (
            <button type="button" onClick={() => setInputs({ ...DEFAULTS, shock_bp: inputs.shock_bp })}>
              Başa döndür
            </button>
          )}
        </div>
        <p className="note">BDDK bunları yayınlamıyor. Kendi bankan için doğru olanı gir.</p>
        <div className="assumptions">
          <Slider
            label="Mevduat faizi değişimin ne kadarını izler?"
            hint="1 = tamamını. 0,8 = faiz 1 puan artınca mevduat 0,8 puan artar."
            value={inputs.deposit_beta}
            min={0}
            max={1.2}
            step={0.05}
            format={(v) => plain(v, 2)}
            onChange={set("deposit_beta")}
          />
          <Slider
            label="Ticari kredilerin tamamı kaç ayda yenilenir?"
            hint="Krediler bu süreye eşit yayılır."
            value={inputs.commercial_term}
            min={1}
            max={36}
            step={1}
            format={(v) => `${v} ay`}
            onChange={set("commercial_term")}
          />
          <Slider
            label="Değişken faizli tahvillerin payı"
            hint="Hazine'nin TL iç borcunda %35 (Kasım 2026)."
            value={inputs.floating_securities}
            min={0}
            max={1}
            step={0.05}
            format={(v) => percent(v * 100, 0)}
            onChange={set("floating_securities")}
          />
          <Slider
            label="Kredi kartı geliri değişimin ne kadarını izler?"
            hint="Tavanı Merkez Bankası belirliyor ve politika faizini çok az izledi. Bakiyenin bir kısmı da hiç faiz ödemiyor."
            value={inputs.card_beta}
            min={0}
            max={1}
            step={0.02}
            format={(v) => plain(v, 2)}
            onChange={set("card_beta")}
          />
        </div>
      </section>

      {result && (
        <section className="card">
          <h2>Bu sonuca ne kadar güvenilir?</h2>
          <ul>
            <li>
              Hesap, bankaların açıkladığı gelirle neredeyse aynı yerden başlıyor: model {plain(result.base)}, son üç ayın
              yıla çevrilmiş hali {plain(result.reported)} milyar TL.
            </li>
            <li>
              Faizi 3 ay içinde yenilenen varlıkların borçlara oranı modelde {percent(result.sensitive_ratio, 0)}. BDDK
              döviz dahil {percent(result.reported_sensitive_ratio, 0)} açıklıyor.
            </li>
            <li>Döviz işlemleri ve swap maliyeti hesaba dahil değil.</li>
            <li>Bilanço büyümüyor: vadesi dolan her kalem aynı tutarla yenileniyor.</li>
          </ul>
          <details>
            <summary>Sayıları tablo olarak göster</summary>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Kalem</th>
                    <th>Taraf</th>
                    <th>Tutar (milyar TL)</th>
                    <th>Etki (milyar TL)</th>
                  </tr>
                </thead>
                <tbody>
                  {result.items.map((item) => (
                    <tr key={item.name}>
                      <td>{item.name}</td>
                      <td>{item.side}</td>
                      <td>{plain(item.amount)}</td>
                      <td>{signed(item.impact, 1)}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <td colSpan={3}>Toplam</td>
                    <td>{signed(result.change, 1)}</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </details>
        </section>
      )}

      <footer>
        Öğrenme amaçlı bir model, yatırım tavsiyesi değildir. Ziyaretler ve kutunun kullanımı isimsiz sayılıyor, sorunun
        metni sayaca gitmiyor. <a href="https://github.com/alioss8/faiz-soku">Kod</a> ·{" "}
        <a href="https://www.aliosmanilik.dev">Ali Osman Ilık</a>
      </footer>
    </main>
  );
}
