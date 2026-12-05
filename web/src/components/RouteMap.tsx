import { useEffect, useMemo } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { Leg } from "../api";

export interface MapStop { name: string; lat: number; lng: number }

const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
const COLORS = { pickup: "#219EBC", dropoff: "#FB8500", stop: "#FFB703" };

function pin(n: number, color: string) {
  return L.divIcon({
    className: "",
    html: `<div class="pin" style="background:${color};color:${color === COLORS.stop ? "#023047" : "#fff"}">${n}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });
}

function Fit({ points }: { points: [number, number][] }) {
  const map = useMap();
  const key = JSON.stringify(points.length ? [points[0], points[points.length - 1], points.length] : []);
  useEffect(() => {
    if (!points.length) return;
    const b = L.latLngBounds(points);
    if (b.getNorthEast().equals(b.getSouthWest())) map.setView(b.getCenter(), 11);
    else map.fitBounds(b, { padding: [36, 36] });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, map]);
  return null;
}

/**
 * Satellite map (Esri World Imagery, as in the prototype) with numbered stops and the real
 * road route. While the road route is unknown the stops are joined by dashed straight lines.
 */
export function RouteMap({ stops, legs, onRoads, height = 480 }: { stops: MapStop[]; legs?: Leg[]; onRoads?: boolean; height?: number }) {
  const roads = onRoads && legs?.length ? legs.map(l => l.path) : [];
  const points = useMemo(() => [...stops.map(s => [s.lat, s.lng] as [number, number]), ...roads.flat()], [stops, roads]);
  const roundTrip = stops.length > 1 && stops[0].name === stops[stops.length - 1].name;
  return (
    <div className="map" style={{ height }}>
      <MapContainer center={[7.75, 80.75]} zoom={7} scrollWheelZoom style={{ height: "100%" }}>
        <TileLayer url={`${ESRI}/World_Imagery/MapServer/tile/{z}/{y}/{x}`} attribution="Imagery © Esri, Maxar, Earthstar Geographics · Roads © OpenStreetMap" maxZoom={18} />
        <TileLayer url={`${ESRI}/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}`} maxZoom={18} />
        {roads.length > 0 ? (
          <>
            {roads.map((p, i) => <Polyline key={"c" + i} positions={p} pathOptions={{ color: "#023047", weight: 8, opacity: .9 }} />)}
            {roads.map((p, i) => <Polyline key={"r" + i} positions={p} pathOptions={{ color: "#FFB703", weight: 4.5 }} />)}
          </>
        ) : stops.length > 1 && (
          <Polyline positions={stops.map(s => [s.lat, s.lng] as [number, number])} pathOptions={{ color: "#FFB703", weight: 4, dashArray: "10 9" }} />
        )}
        {stops.map((s, i) => {
          const last = i === stops.length - 1;
          if (last && roundTrip && i > 0) return null; // a round trip ends where it starts
          const color = i === 0 ? COLORS.pickup : last ? COLORS.dropoff : COLORS.stop;
          return (
            <Marker key={i + s.name} position={[s.lat, s.lng]} icon={pin(i + 1, color)}>
              <Tooltip direction="top" offset={[0, -14]}>{s.name}</Tooltip>
            </Marker>
          );
        })}
        <Fit points={points} />
      </MapContainer>
    </div>
  );
}
