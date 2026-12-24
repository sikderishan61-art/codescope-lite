import { scoreTone, type Tone } from "@/shared/lib/format";
import { toneColor } from "./utils";

const toneWord: Record<Tone, string> = { good: "Healthy", warn: "Fair", serious: "At risk", critical: "Critical" };

/** Single headline value as a ring. Colour follows the status palette; the word repeats it. */
export function ScoreRing({ score, grade, size = 132 }: { score: number; grade?: string; size?: number }) {
  const stroke = 9;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const tone = scoreTone(score);
  return (
    <div className="relative inline-grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} role="img" aria-label={`Health score ${score} out of 100, ${toneWord[tone]}${grade ? `, grade ${grade}` : ""}`} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--hover)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={toneColor(tone)} strokeWidth={stroke} strokeLinecap="round" strokeDasharray={`${(score / 100) * c} ${c}`} />
      </svg>
      <div className="absolute inset-0 grid place-content-center text-center">
        <span className="tnum text-3xl leading-none font-semibold tracking-tight text-fg">{score}</span>
        <span className="mt-1 text-xs text-muted">{toneWord[tone]}</span>
      </div>
    </div>
  );
}
