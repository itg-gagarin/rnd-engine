// Scores against R&D's sheet, beside the prediction written before it (test protocol steps 2 and 4).
export interface Prediction { identified: number; mat: number; size: number; part: number; price_pct: number; locked_at?: string | null }
export interface ScoreData { agg: Record<string, number>; price: Record<string, { engine: number; rnd: number; diff_pct: number }> }

const pct = (x?: number) => (typeof x === 'number' ? `${Math.round(100 * x)}%` : '–');
const ROWS: [string, string][] = [['identified', 'Parts identified'], ['mat', 'Material'], ['size', 'Size'], ['part', 'Part score']];

export function ScoreTable({ score, prediction, blind }: { score: ScoreData | Record<string, number>; prediction?: Prediction | null; blind: boolean | null }) {
  // a scored costing stores {agg, price}; a comparison run stores the shares directly (17 Dec 2026: run 41's page crashed)
  const agg = ((score as ScoreData).agg ?? score) as Record<string, number>;
  const sell = (score as ScoreData).price?.selling;
  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>Score against R&amp;D's sheet <span className={`pill ${blind ? 'done' : 'blocked'}`}>{blind ? 'blind test' : 'in-sample: not a test'}</span></h3>
      <table>
        <thead><tr><th /><th>Predicted</th><th>Actual</th></tr></thead>
        <tbody>
          {ROWS.map(([k, label]) => (
            <tr key={k}><td>{label}</td><td>{prediction ? `${prediction[k as keyof Prediction]}%` : '–'}</td><td><b>{pct(agg[k])}</b></td></tr>
          ))}
          <tr><td>Selling price vs R&amp;D</td><td>{prediction ? `±${prediction.price_pct}%` : '–'}</td>
            <td><b>{sell ? `${sell.diff_pct > 0 ? '+' : ''}${sell.diff_pct}%` : '–'}</b>{sell && <span className="muted"> ({sell.engine?.toFixed?.(2)} vs R&amp;D {sell.rnd?.toFixed?.(2)} USD)</span>}</td></tr>
          <tr><td className="muted">Quantity / precision</td><td /><td className="muted">{pct(agg.q)} / {pct(agg.precision)}</td></tr>
        </tbody>
      </table>
      {!blind && <p className="muted">This product's R&amp;D sheet had been seen before this run, so it is not reported as a test (protocol step 6).</p>}
      <p className="muted">Line-by-line comparison: download score.json below. Code the cause of each difference with <code>python -m ladder.learn causes</code> (docs/engine/HOW_TO_RUN.md section 7).</p>
    </div>
  );
}
