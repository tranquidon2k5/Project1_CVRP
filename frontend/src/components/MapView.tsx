import React, { useMemo } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polyline, Tooltip, CircleMarker } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';

// Fix Leaflet icon issue
import icon from 'leaflet/dist/images/marker-icon.png';
import iconShadow from 'leaflet/dist/images/marker-shadow.png';

let DefaultIcon = L.icon({
    iconUrl: icon,
    shadowUrl: iconShadow,
    iconSize: [25, 41],
    iconAnchor: [12, 41]
});

L.Marker.prototype.options.icon = DefaultIcon;

interface Location {
    id: string;
    lat: number;
    lng: number;
    demand: number;
    type?: string;
}

interface RouteStep {
    location_id: string;
    lat: number;
    lng: number;
    type: string;
    demand_delivered: number;
    arrival_time?: number;
    distance_from_last: number;
    path_geometry?: number[][];
}

interface Route {
    vehicle_id: number;
    steps: RouteStep[];
    total_distance: number;
    total_load: number;
}

interface MapProps {
    locations: Location[];
    depot: Location | null;
    routes: Route[];
}

const COLORS = [
    'blue', 'red', 'green', 'purple', 'orange', 'black', 'cyan',
    'magenta', 'darkgreen', 'deeppink', 'teal', 'brown', 'indigo', 'gold',
    'maroon', 'olive', 'navy', 'orangered', 'royalblue', 'crimson'
];

export const MapView = ({ locations, depot, routes }: MapProps) => {
    // Calculate center
    const center = depot ? [depot.lat, depot.lng] : (locations.length > 0 ? [locations[0].lat, locations[0].lng] : [10.762622, 106.660172]);

    // Map location info from routes for coloring and arrival times
    const locationInfo = useMemo(() => {
        const info = new Map<string, { color: string, arrivalTime?: number }>();
        routes.forEach((route, idx) => {
            const color = COLORS[idx % COLORS.length];
            route.steps.forEach(step => {
                if (step.type !== 'depot') {
                    info.set(step.location_id, { 
                        color, 
                        arrivalTime: step.arrival_time 
                    });
                }
            });
        });
        return info;
    }, [routes]);

    const formatTime = (hours?: number) => {
        if (hours === undefined) return 'N/A';
        const h = Math.floor(hours);
        const m = Math.round((hours - h) * 60);
        return `+${h}h ${m}m`;
    };

    return (
        <MapContainer center={center as [number, number]} zoom={13} style={{ height: '100%', width: '100%' }}>
            <TileLayer
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution='&copy; OpenStreetMap contributors'
            />
            
            {/* Depot */}
            {depot && (
                <Marker position={[depot.lat, depot.lng]}>
                    <Popup>
                        <strong>Depot</strong><br/>
                        Start Point
                    </Popup>
                </Marker>
            )}

            {/* Customers */}
            {locations.map(loc => {
                 if (loc.type?.includes('depot')) return null;
                 
                 const info = locationInfo.get(loc.id);
                 const color = info?.color || 'gray'; // Default gray if not in any route (unlikely)
                 
                 return (
                    <CircleMarker 
                        key={loc.id} 
                        center={[loc.lat, loc.lng]}
                        pathOptions={{ color: color, fillColor: color, fillOpacity: 0.7 }}
                        radius={6}
                    >
                        <Popup>
                            <strong>ID: {loc.id}</strong><br/>
                            Demand: {loc.demand}<br/>
                            {info?.arrivalTime !== undefined && (
                                <>Est. Arrival: {formatTime(info.arrivalTime)}<br/></>
                            )}
                        </Popup>
                    </CircleMarker>
                 );
            })}

            {/* Routes */}
            {routes.map((route, idx) => {
                const color = COLORS[idx % COLORS.length];
                
                // Vẽ đường thẳng nối các điểm (đường chim bay) để giao diện gọn gàng
                // Dù khoảng cách và thời gian vẫn được tính theo đường giao thông thực tế (OSRM)
                const positions = route.steps.map(step => [step.lat, step.lng]);
                
                return (
                    <Polyline 
                        key={route.vehicle_id} 
                        positions={positions as [number, number][]} 
                        pathOptions={{ 
                            color: color, 
                            weight: 3, 
                            opacity: 0.7, 
                            dashArray: '10, 5' // Tạo nét đứt
                        }}
                    >
                        <Tooltip sticky>
                            Vehicle {route.vehicle_id} (Load: {route.total_load.toFixed(1)}, Distance: {route.total_distance.toFixed(2)} km)
                        </Tooltip>
                    </Polyline>
                );
            })}
        </MapContainer>
    );
};


