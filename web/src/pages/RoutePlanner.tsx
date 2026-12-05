import { useNavigate } from "react-router";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { TripEditor } from "../components/PlaceSearch";
import { RouteMap } from "../components/RouteMap";
import { useLoadFromUrl, ErrorBanner, Icon, Kpi, PageHead, Spinner, fmtDate, googleMapsUrl, isoDate, useDebounced, useDraft } from "../lib";

export default function RoutePlanner() {
  const loadError = useLoadFromUrl();
  const { draft, update } = useDraft();
  const nav = useNavigate();
  const stops = [draft.pickup, ...draft.destinations, draft.dropoff].filter(Boolean);
  const dStops = useDebounced(stops, 250);
  const ok = dStops.length >= 2 && !(dStops.length === 2 && dStops[0] === dStops[1]);
  const route = useQuery({ queryKey: ["route", dStops], queryFn: () => api.route(dStops), enabled: ok, placeholderData: keepPreviousData, staleTime: Infinity });
  const r = ok ? route.data : undefined;
  const legs = r && r.legs.length === dStops.length - 1 ? r.legs : [];
  const mapStops = legs.length
    ? dStops.map((n, i) => { const pt = i < legs.length ? legs[i].path[0] : legs[legs.length - 1].path.at(-1)!; return { name: n, lat: pt[0], lng: pt[1] }; })
    : [];

  // Day of each stop: spread evenly over the tour, as the pricing does.
  const day = (i: number) => (dStops.length <= 1 ? 1 : Math.round((i * (draft.days - 1)) / (dStops.length - 1)) + 1);
  const dateOf = (i: number) => { const d = new Date(draft.start_date + "T00:00"); d.setDate(d.getDate() + day(i) - 1); return isoDate(d); };

  return (
    <>
      <PageHead crumb="Transport & Pricing" title="Route Planner">
        {stops.length >= 2 && <a className="btn g" href={googleMapsUrl(stops)} target="_blank" rel="noopener"><Icon name="ext" size={16} /> Open in Google Maps</a>}
        <button className="btn" onClick={() => nav("/planner")}><Icon name="calc" size={16} /> Use in quotation</button>
      </PageHead>
      {loadError && <ErrorBanner error={loadError} />}
      <div className="g" style={{ gridTemplateColumns: "minmax(320px, 1fr) minmax(0, 1.6fr)", alignItems: "start" }}>
        <div className="wc">
          <b>Trip locations</b>
          <TripEditor draft={draft} update={update} />
          {r?.best_order && r.best_order.saves_km >= 5 && r.best_order.destinations.join() !== draft.destinations.join() && (
            <div className="banner info" style={{ margin: "12px 0 0" }}>
              <Icon name="route" /><span style={{ flex: 1 }}><b>Shortest order saves {Math.round(r.best_order.saves_km)} km</b><br />{r.best_order.destinations.join(" → ")}</span>
              <button className="btn sm" onClick={() => update({ destinations: r.best_order!.destinations })}>Use it</button>
            </div>
          )}
          <div className="g" style={{ gridTemplateColumns: "1fr 1fr", margin: "14px 0" }}>
            <Kpi k={r?.on_roads === false ? "Distance (estimated)" : "Road distance"} v={r ? `${Math.round(r.distance_km)} km` : "—"} cls="soft" />
            <Kpi k="Driving time" v={r ? `~${Math.round(r.driving_hours)} h` : "—"} cls="soft" />
          </div>
          <div className="row sp"><b>Legs</b>{route.isFetching && <Spinner />}</div>
          {route.isError && <ErrorBanner error={route.error} retry={() => route.refetch()} />}
          {!ok && <div className="k" style={{ marginTop: 10 }}>Add a pickup, destinations and a drop-off to see the route.</div>}
          <div style={{ marginTop: 6 }}>
            {legs.map((l, i) => (
              <div className="li" key={i} style={{ alignItems: "flex-start" }}>
                <span><span className="tag" style={{ marginRight: 8 }}>Day {day(i)}</span>{l.start} → {l.end}<div className="k" style={{ marginTop: 3 }}>{fmtDate(dateOf(i))}</div></span>
                <b>{Math.round(l.km)} km · {l.hours.toFixed(1)} h</b>
              </div>
            ))}
          </div>
          {r?.on_roads === false && <div className="banner" style={{ marginTop: 12 }}><Icon name="info" /> The road router could not be reached, so distances are straight-line estimates.</div>}
        </div>
        <RouteMap stops={mapStops} legs={legs} onRoads={r?.on_roads} height={640} />
      </div>
    </>
  );
}
