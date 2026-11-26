import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { getSeverityStyle } from '../utils/formatters';

export default function LeafletMap({
  markers = [],
  onSelectMarker,
  heightClass = 'h-[460px]',
  defaultCenter = [20.5937, 78.9629],
  defaultZoom = 4,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: defaultCenter,
      zoom: defaultZoom,
      zoomControl: true,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map);

    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();

    if (!markers || markers.length === 0) {
      map.setView(defaultCenter, defaultZoom);
      return;
    }

    const bounds = [];
    markers.forEach((m) => {
      const style = getSeverityStyle(m.overall_severity);
      const circle = L.circleMarker([m.latitude, m.longitude], {
        radius: m.overall_severity === 'HIGH' ? 11 : m.overall_severity === 'MEDIUM' ? 9 : 8,
        color: '#0F172A',
        weight: 1.5,
        fillColor: style.hex,
        fillOpacity: 0.9,
      });

      const damageList = m.damage_classes?.length ? m.damage_classes.join(', ') : 'None';
      circle.bindTooltip(
        `${m.id} • ${m.overall_severity} (${damageList})`,
        { direction: 'top', offset: [0, -6] }
      );

      circle.on('click', () => {
        if (onSelectMarker) onSelectMarker(m);
      });

      circle.addTo(group);
      bounds.push([m.latitude, m.longitude]);
    });

    if (bounds.length === 1) {
      map.setView(bounds[0], 14);
    } else if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 15 });
    }
  }, [markers, onSelectMarker]);

  return (
    <div
      ref={containerRef}
      className={`w-full ${heightClass} rounded-2xl border border-slate-200 overflow-hidden z-0`}
    />
  );
}
