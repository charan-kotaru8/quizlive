import { useState, useEffect, useRef, useMemo, useCallback, memo } from 'react';
import { motion, AnimatePresence } from 'motion/react';

/* ═══════════════════════════════════════════════════════════════════════════
   Leaderboard.jsx — drop-in replacement
   ───────────────────────────────────────────────────────────────────────────
   Props:
     players          : [{ player_id, nickname, score, rank }]   (required)
     currentPlayerId   : string   — highlights "YOU" on that row   (optional)
     title             : string   — heading text                  (optional)

   Usage (same shape your GameContext already provides):
     <Leaderboard players={game.leaderboard} currentPlayerId={game.playerId} />
   ═══════════════════════════════════════════════════════════════════════════ */

// Fun creature/monster emoji pool — no external images, zero network cost,
// crisp at any size, no licensing concerns.
const AVATAR_POOL = [
  '🐲','🦖','🐙','👾','🤖','🦄','🐸','🦋','🐢','🦊',
  '🐧','🦁','🐯','🐻','🐨','🐼','🦉','🦅','🐺','🦈',
  '🐳','🐬','🦑','🦂','🐝','🦇','🦜','🦎','🐊','🦩',
];

// Deterministic hash — same player always gets the same avatar,
// so it never "flickers" to a different emoji on re-render.
function avatarFor(playerId) {
  let hash = 0;
  for (let i = 0; i < playerId.length; i++) {
    hash = (hash * 31 + playerId.charCodeAt(i)) >>> 0;
  }
  return AVATAR_POOL[hash % AVATAR_POOL.length];
}

const RANK_COLORS = {
  1: { c: '#FFD700', glow: 'rgba(255,215,0,0.55)',  label: '🥇' },
  2: { c: '#C9D6E3', glow: 'rgba(201,214,227,0.45)', label: '🥈' },
  3: { c: '#CD7F32', glow: 'rgba(205,127,50,0.45)',  label: '🥉' },
};

/* ── Smooth count-up for score numbers ───────────────────────────────────── */
function useCountUp(value, duration = 650) {
  const [display, setDisplay] = useState(value);
  const prevRef = useRef(value);
  const rafRef  = useRef(null);

  useEffect(() => {
    const start = prevRef.current;
    const end   = value;
    if (start === end) { setDisplay(end); return; }

    const t0 = performance.now();
    function tick(now) {
      const p = Math.min((now - t0) / duration, 1);
      const eased = 1 - Math.pow(1 - p, 3); // ease-out cubic
      setDisplay(Math.round(start + (end - start) * eased));
      if (p < 1) {
        rafRef.current = requestAnimationFrame(tick);
      } else {
        prevRef.current = end;
      }
    }
    rafRef.current = requestAnimationFrame(tick);
    return () => rafRef.current && cancelAnimationFrame(rafRef.current);
  }, [value, duration]);

  return display;
}

/* ── Fullscreen toggle (real browser Fullscreen API, hides browser chrome —
     ideal for a classroom projector) with silent fallback if blocked ─────── */
function useFullscreenToggle(ref) {
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    const handler = () => setIsFullscreen(!!document.fullscreenElement);
    document.addEventListener('fullscreenchange', handler);
    return () => document.removeEventListener('fullscreenchange', handler);
  }, []);

  const toggle = useCallback(async () => {
    try {
      if (!document.fullscreenElement) {
        await ref.current?.requestFullscreen?.();
      } else {
        await document.exitFullscreen?.();
      }
    } catch {
      // Fullscreen API unsupported/blocked — component already renders
      // large by default, so this just no-ops instead of breaking anything.
    }
  }, [ref]);

  return [isFullscreen, toggle];
}

/* ── Animated score number ───────────────────────────────────────────────── */
function ScoreCount({ score, size = '1.4rem', color = 'var(--gold)' }) {
  const display = useCountUp(score);
  return (
    <span style={{
      fontFamily: 'var(--font-display)', fontWeight: 900,
      fontSize: size, color, lineHeight: 1,
    }}>
      {display.toLocaleString()}
    </span>
  );
}

/* ── Rank delta badge (▲2 / ▼1) ──────────────────────────────────────────── */
function DeltaBadge({ delta }) {
  if (!delta) return null;
  const up = delta > 0;
  return (
    <motion.span
      initial={{ opacity: 0, scale: 0.5, y: up ? 6 : -6 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      exit={{ opacity: 0 }}
      transition={{ type: 'spring', stiffness: 400, damping: 18 }}
      style={{
        display: 'inline-flex', alignItems: 'center', gap: 2,
        fontSize: '0.72rem', fontWeight: 800,
        color: up ? '#4ade80' : '#f43f5e',
        background: up ? 'rgba(74,222,128,0.15)' : 'rgba(244,63,94,0.15)',
        border: `1px solid ${up ? 'rgba(74,222,128,0.4)' : 'rgba(244,63,94,0.4)'}`,
        borderRadius: 999, padding: '0.15rem 0.45rem',
      }}
    >
      {up ? '▲' : '▼'}{Math.abs(delta)}
    </motion.span>
  );
}

/* ── One podium block (top 3) ────────────────────────────────────────────── */
const PodiumBlock = memo(function PodiumBlock({ player, place, isMe }) {
  const rc     = RANK_COLORS[place];
  const height = place === 1 ? 200 : place === 2 ? 150 : 120;
  const avatar = avatarFor(player.player_id);

  return (
    <motion.div
      layout
      layoutId={`podium-${player.player_id}`}
      transition={{ type: 'spring', stiffness: 260, damping: 26 }}
      style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center',
        gap: '0.5rem', flex: 1, minWidth: 0,
      }}
    >
      {/* Avatar */}
      <div style={{
        width: place === 1 ? 76 : 60, height: place === 1 ? 76 : 60,
        borderRadius: '50%',
        background: `radial-gradient(circle at 35% 35%, ${rc.c}40, ${rc.c}10)`,
        border: `2.5px solid ${rc.c}`,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontSize: place === 1 ? '2.4rem' : '1.9rem',
        boxShadow: `0 0 24px ${rc.glow}`,
        animation: place === 1 ? 'lb-crownPulse 2.4s ease-in-out infinite' : 'none',
      }}>
        {avatar}
      </div>

      <div style={{ fontSize: place === 1 ? '1.6rem' : '1.3rem' }}>{rc.label}</div>

      <div style={{
        fontFamily: 'var(--font-heading)', fontWeight: 700,
        fontSize: place === 1 ? '1.15rem' : '0.95rem',
        color: isMe ? 'var(--cyan)' : 'var(--text-bright)',
        textAlign: 'center', maxWidth: '100%',
        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
      }}>
        {player.nickname}{isMe ? ' (you)' : ''}
      </div>

      <ScoreCount score={player.score} size={place === 1 ? '1.5rem' : '1.15rem'} color={rc.c} />

      {/* Podium block */}
      <div style={{
        width: '100%', height, borderRadius: '10px 10px 0 0',
        background: `linear-gradient(180deg, ${rc.c}30, ${rc.c}08)`,
        border: `1.5px solid ${rc.c}55`, borderBottom: 'none',
        boxShadow: `0 -8px 30px ${rc.glow}`,
      }} />
    </motion.div>
  );
});

/* ── One list row (ranks 4+) ─────────────────────────────────────────────── */
const ListRow = memo(function ListRow({ player, isMe, delta }) {
  const avatar = avatarFor(player.player_id);
  return (
    <motion.div
      layout
      layoutId={`row-${player.player_id}`}
      initial={{ opacity: 0, x: -16 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 16 }}
      transition={{ type: 'spring', stiffness: 320, damping: 30 }}
      style={{
        display: 'flex', alignItems: 'center', gap: '0.9rem',
        padding: '0.65rem 1.1rem', borderRadius: 12,
        background: isMe ? 'rgba(124,58,237,0.15)' : 'rgba(255,255,255,0.03)',
        border: `1px solid ${isMe ? 'rgba(124,58,237,0.4)' : 'rgba(255,255,255,0.06)'}`,
      }}
    >
      <span style={{
        fontFamily: 'var(--font-display)', fontWeight: 900,
        fontSize: '1rem', color: 'var(--text-dim)', minWidth: 32, textAlign: 'center',
      }}>
        #{player.rank}
      </span>

      <div style={{
        width: 40, height: 40, borderRadius: '50%', flexShrink: 0,
        background: 'rgba(255,255,255,0.05)', border: '1.5px solid rgba(255,255,255,0.12)',
        display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.3rem',
      }}>
        {avatar}
      </div>

      <span style={{
        flex: 1, fontWeight: isMe ? 700 : 500, fontSize: '1rem',
        color: isMe ? 'var(--text-bright)' : 'var(--text-mid)',
        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
      }}>
        {player.nickname}{isMe ? ' (you)' : ''}
      </span>

      <AnimatePresence>
        {delta ? <DeltaBadge delta={delta} /> : null}
      </AnimatePresence>

      <ScoreCount score={player.score} size="1.05rem" />
    </motion.div>
  );
});

/* ── Main component ──────────────────────────────────────────────────────── */
export default function Leaderboard({ players = [], currentPlayerId = null, title = 'Leaderboard' }) {
  const containerRef = useRef(null);
  const [isFullscreen, toggleFullscreen] = useFullscreenToggle(containerRef);

  const sorted = useMemo(
    () => [...players].sort((a, b) => a.rank - b.rank),
    [players]
  );
  const top3  = sorted.slice(0, 3);
  const rest  = sorted.slice(3);

  // ── Track rank deltas between updates for the ▲/▼ badges ────────────────
  const prevRanksRef = useRef({});
  const [deltas, setDeltas] = useState({});

  useEffect(() => {
    const nextDeltas = {};
    sorted.forEach(p => {
      const prev = prevRanksRef.current[p.player_id];
      if (prev !== undefined && prev !== p.rank) {
        nextDeltas[p.player_id] = prev - p.rank; // positive = moved up
      }
    });
    setDeltas(nextDeltas);

    const t = setTimeout(() => {
      const snapshot = {};
      sorted.forEach(p => { snapshot[p.player_id] = p.rank; });
      prevRanksRef.current = snapshot;
      setDeltas({});
    }, 2400);

    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [players]);

  return (
    <div
      ref={containerRef}
      style={{
        position: 'relative',
        width: '100%',
        height: isFullscreen ? '100vh' : '100%',
        minHeight: isFullscreen ? '100vh' : 420,
        background: isFullscreen
          ? 'radial-gradient(ellipse at top, #12102a 0%, #05050f 70%)'
          : 'transparent',
        borderRadius: isFullscreen ? 0 : 20,
        padding: isFullscreen ? '3rem 2rem' : '1.5rem',
        display: 'flex', flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      <style>{`
        @keyframes lb-crownPulse {
          0%, 100% { box-shadow: 0 0 24px rgba(255,215,0,0.55); transform: scale(1); }
          50%      { box-shadow: 0 0 40px rgba(255,215,0,0.85); transform: scale(1.05); }
        }
      `}</style>

      {/* Header */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        marginBottom: isFullscreen ? '2.5rem' : '1.25rem', flexShrink: 0,
      }}>
        <h2 style={{
          fontFamily: 'var(--font-display)', fontWeight: 900,
          fontSize: isFullscreen ? '2.2rem' : '1.3rem',
          letterSpacing: '0.06em',
          background: 'linear-gradient(135deg, var(--gold), var(--orange))',
          WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
          backgroundClip: 'text', margin: 0,
        }}>
          🏆 {title}
        </h2>

        <button
          onClick={toggleFullscreen}
          style={{
            background: 'rgba(255,255,255,0.06)',
            border: '1px solid rgba(255,255,255,0.15)',
            borderRadius: 10, color: 'var(--text-mid)',
            padding: '0.5rem 0.9rem', fontSize: '0.85rem', fontWeight: 600,
            cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.4rem',
          }}
        >
          {isFullscreen ? '⤡ Exit Fullscreen' : '⛶ Fullscreen'}
        </button>
      </div>

      {/* Podium — top 3 */}
      {top3.length > 0 && (
        <div style={{
          display: 'flex', alignItems: 'flex-end', justifyContent: 'center',
          gap: isFullscreen ? '2rem' : '0.75rem',
          maxWidth: isFullscreen ? 700 : 480, margin: '0 auto',
          width: '100%', marginBottom: isFullscreen ? '2.5rem' : '1.5rem',
          flexShrink: 0,
        }}>
          {/* Render order: 2nd, 1st, 3rd — classic podium shape */}
          {[top3[1], top3[0], top3[2]].map((p, i) => {
            if (!p) return <div key={i} style={{ flex: 1 }} />;
            const place = p === top3[0] ? 1 : p === top3[1] ? 2 : 3;
            return (
              <PodiumBlock
                key={p.player_id}
                player={p}
                place={place}
                isMe={p.player_id === currentPlayerId}
              />
            );
          })}
        </div>
      )}

      {/* Ranks 4+ */}
      {rest.length > 0 && (
        <div style={{
          flex: 1, overflowY: 'auto',
          display: 'flex', flexDirection: 'column', gap: '0.5rem',
          maxWidth: isFullscreen ? 680 : '100%', width: '100%', margin: '0 auto',
        }}>
          <AnimatePresence initial={false}>
            {rest.map(p => (
              <ListRow
                key={p.player_id}
                player={p}
                isMe={p.player_id === currentPlayerId}
                delta={deltas[p.player_id]}
              />
            ))}
          </AnimatePresence>
        </div>
      )}

      {sorted.length === 0 && (
        <div style={{ textAlign: 'center', color: 'var(--text-dim)', padding: '3rem 0' }}>
          Waiting for scores…
        </div>
      )}
    </div>
  );
}