import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type Place } from "../api";
import { Icon, useDebounced, type Draft } from "../lib";

/** Search box for any town, village or tourist site in Sri Lanka (GET /places?q=). */
export function PlaceSearch({ placeholder, onPick }: { placeholder: string; onPick: (name: string) => void }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [hl, setHl] = useState(0);
  const dq = useDebounced(q.trim(), 200);
  const res = useQuery({ queryKey: ["places", dq], queryFn: () => api.places(dq, dq ? 12 : 10), enabled: open, staleTime: 600_000 });
  const items: Place[] = res.data ?? [];
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => setHl(0), [dq]);

  const pick = (p: Place) => { onPick(p.name); setQ(""); setOpen(false); };
  return (
    <div className="srwrap" ref={box}>
      <Icon name="search" size={16} />
      <input
        value={q} placeholder={placeholder} aria-label={placeholder} autoComplete="off"
        onChange={e => { setQ(e.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 180)}
        onKeyDown={e => {
          if (e.key === "ArrowDown") { e.preventDefault(); setHl(h => Math.min(h + 1, items.length - 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setHl(h => Math.max(h - 1, 0)); }
          if (e.key === "Enter" && items[hl]) { e.preventDefault(); pick(items[hl]); }
          if (e.key === "Escape") setOpen(false);
        }}
      />
      {res.isFetching && <span className="spin" style={{ width: 14, height: 14 }} />}
      {open && (
        <div className="srbox" role="listbox">
          {!dq && <div className="srh">Popular places</div>}
          {res.isError && <div className="srh">Can't reach the server to search places.</div>}
          {dq && !res.isFetching && res.isSuccess && !items.length && <div className="srh">No place called “{dq}”. Try the nearest town.</div>}
          {items.map((p, i) => (
            <button key={p.name} type="button" className={"sri" + (i === hl ? " hl" : "")} onMouseDown={e => e.preventDefault()} onClick={() => pick(p)} onMouseEnter={() => setHl(i)}>
              <span style={{ color: "var(--o)" }}><Icon name="pin" size={16} /></span>
              <span><b style={{ fontSize: 13.5 }}>{p.name}</b>
                <small>{[!p.popular && p.kind !== "Town" ? p.kind : null, p.district || p.region].filter(Boolean).join(" · ")}</small></span>
              {p.popular && <span className="pop">Popular</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Chip({ text, cls, onRemove }: { text: string; cls?: string; onRemove: () => void }) {
  return (
    <span className={"stopc " + (cls ?? "")}>{text}
      <button type="button" aria-label={"Remove " + text} onClick={onRemove}><Icon name="x" size={12} /></button>
    </span>
  );
}

/** Pickup, destinations (in visiting order) and drop-off, as in the prototype's planner. */
export function TripEditor({ draft, update }: { draft: Draft; update: (p: Partial<Draft>) => void }) {
  const dests = draft.destinations;
  return (
    <>
      <span className="lbl">Pickup location</span>
      <div className="wstops">
        {draft.pickup && <Chip text={draft.pickup} cls="pk" onRemove={() => update({ pickup: "" })} />}
        <PlaceSearch placeholder={draft.pickup ? "Change pickup location…" : "Pickup – airport, hotel, town…"} onPick={n => update({ pickup: n })} />
      </div>

      <span className="lbl">Destinations (in visiting order)</span>
      <div className="wstops">
        {dests.map((d, i) => <Chip key={i + d} text={`${i + 1}. ${d}`} onRemove={() => update({ destinations: dests.filter((_, j) => j !== i) })} />)}
        {dests.length < 10 && <PlaceSearch placeholder="Search any town or place in Sri Lanka…" onPick={n => update({ destinations: [...dests, n] })} />}
      </div>

      <div className="row sp" style={{ margin: "14px 0 6px" }}>
        <span className="lbl" style={{ margin: 0 }}>Drop-off location</span>
        <span className="row" style={{ gap: 4 }}>
          {draft.pickup && draft.pickup !== draft.dropoff && <button type="button" className="link sm" onClick={() => update({ dropoff: draft.pickup })}>Same as pickup</button>}
          {draft.pickup && draft.dropoff && <button type="button" className="link sm" onClick={() => update({ pickup: draft.dropoff, dropoff: draft.pickup })}>⇅ Swap</button>}
        </span>
      </div>
      <div className="wstops">
        {draft.dropoff && <Chip text={draft.dropoff} cls="dp" onRemove={() => update({ dropoff: "" })} />}
        <PlaceSearch placeholder={draft.dropoff ? "Change drop-off location…" : "Drop-off – airport, hotel, town…"} onPick={n => update({ dropoff: n })} />
      </div>
    </>
  );
}
