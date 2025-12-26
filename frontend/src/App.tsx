import React, { useState, useEffect } from 'react';
import { uploadFile, solveCVRP, getJobStatus, getJobResult } from './api/client';
import { MapView } from './components/MapView';
import { Truck, MapPin, Loader2 } from 'lucide-react';

function App() {
  const [locations, setLocations] = useState<any[]>([]);
  const [depot, setDepot] = useState<any>(null);
  const [numVehicles, setNumVehicles] = useState(5);
  const [capacity, setCapacity] = useState(100);
  const [algorithm, setAlgorithm] = useState('kmeans');
  const [distanceMode, setDistanceMode] = useState('haversine');
  
  const [loading, setLoading] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setLoading(true);
      try {
        const data = await uploadFile(e.target.files[0]);
        setLocations(data.locations);
        setDepot(data.depot);
        setResult(null);
        setJobId(null);
        setJobStatus(null);
      } catch (err: any) {
        setError(err.response?.data?.detail || "Upload failed");
      } finally {
        setLoading(false);
      }
    }
  };

  const handleSolve = async () => {
    if (!depot) return;
    setLoading(true);
    setError(null);
    try {
      const input = {
        locations,
        depot,
        num_vehicles: numVehicles,
        vehicle_capacity: capacity,
        algorithm,
        distance_mode: distanceMode
      };
      const res = await solveCVRP(input);
      setJobId(res.job_id);
      setJobStatus('queued');
    } catch (err: any) {
      setError(err.response?.data?.detail || "Optimization failed");
      setLoading(false);
    }
  };

  // Polling
  useEffect(() => {
    let interval: any;
    if (jobId && jobStatus !== 'completed' && jobStatus !== 'failed') {
      interval = setInterval(async () => {
        try {
          const status = await getJobStatus(jobId);
          setJobStatus(status.status);
          if (status.status === 'completed') {
            const res = await getJobResult(jobId);
            setResult(res);
            setLoading(false);
          } else if (status.status === 'failed') {
            setError(status.error || "Job failed");
            setLoading(false);
          }
        } catch (e) {
          console.error(e);
        }
      }, 2000);
    }
    return () => clearInterval(interval);
  }, [jobId, jobStatus]);

  return (
    <div className="flex h-screen w-full flex-col md:flex-row bg-gray-50">
      {/* Sidebar */}
      <div className="w-full md:w-1/3 p-6 bg-white shadow-lg z-10 overflow-y-auto">
        <h1 className="text-2xl font-bold mb-6 text-blue-600 flex items-center gap-2">
          <Truck className="w-8 h-8" /> CVRP Solver
        </h1>

        <div className="space-y-6">
          {/* Upload */}
          <div className="p-4 border-2 border-dashed border-gray-300 rounded-lg bg-gray-50 hover:bg-blue-50 transition">
            <label className="block text-sm font-medium text-gray-700 mb-2">Upload CSV (lat, lng, demand)</label>
            <input type="file" accept=".csv" onChange={handleFileUpload} className="w-full text-sm" />
          </div>

          {depot && (
             <div className="bg-green-50 p-3 rounded text-sm text-green-800 flex items-center gap-2">
                <MapPin className="w-4 h-4"/> 
                Loaded {locations.length} locations. Depot found.
             </div>
          )}

          {/* Params */}
          <div className="space-y-4">
             <div>
                <label className="block text-sm font-medium text-gray-700">Number of Vehicles</label>
                <input 
                  type="number" 
                  value={numVehicles} 
                  onChange={e => setNumVehicles(parseInt(e.target.value))}
                  className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm border p-2"
                />
             </div>
             <div>
                <label className="block text-sm font-medium text-gray-700">Vehicle Capacity</label>
                <input 
                  type="number" 
                  value={capacity} 
                  onChange={e => setCapacity(parseInt(e.target.value))}
                  className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm border p-2"
                />
             </div>
             <div>
                <label className="block text-sm font-medium text-gray-700">Algorithm</label>
                <select 
                  value={algorithm} 
                  onChange={e => setAlgorithm(e.target.value)}
                  className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm border p-2"
                >
                    <option value="kmeans">K-Means + Greedy TSP</option>
                    <option value="genetic">Genetic Algorithm</option>
                    <option value="backtracking">Backtracking (Exact)</option>
                </select>
                {algorithm === 'backtracking' && locations.length > 20 && (
                  <p className="mt-1 text-xs text-amber-600 bg-amber-50 p-2 rounded">
                    ⚠️ Cảnh báo: Backtracking với {locations.length} locations có thể rất chậm. Khuyến nghị sử dụng cho &lt; 20 locations.
                  </p>
                )}
             </div>
             <div>
                <label className="block text-sm font-medium text-gray-700">Distance Mode</label>
                <select 
                  value={distanceMode} 
                  onChange={e => setDistanceMode(e.target.value)}
                  className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm border p-2"
                >
                    <option value="haversine">Đường chim bay (Haversine) - Nhanh</option>
                    <option value="osrm">Đường giao thông thực tế (OSRM) - Chính xác</option>
                </select>
                {distanceMode === 'osrm' && (
                  <p className="mt-1 text-xs text-gray-500">
                    Cần kết nối internet. Sử dụng OSRM public API để tính khoảng cách đường bộ thực tế.
                  </p>
                )}
             </div>
          </div>

          <button 
            onClick={handleSolve} 
            disabled={loading || !depot}
            className="w-full flex justify-center items-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none disabled:bg-gray-400 transition"
          >
            {loading ? <Loader2 className="animate-spin w-4 h-4 mr-2"/> : "Optimize Routes"}
          </button>
          
          {error && (
            <div className="text-red-500 text-sm p-2 bg-red-50 rounded">
              {error}
            </div>
          )}

          {/* Stats */}
          {result && (
             <div className="space-y-2 border-t pt-4">
                <h3 className="font-semibold text-gray-800">Results</h3>
                
                {/* Hiển thị lỗi nếu không tìm được lời giải */}
                {result.error ? (
                  <div className="bg-red-50 border border-red-200 text-red-700 p-3 rounded-md">
                    <p className="font-medium">❌ {result.error}</p>
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-2 text-sm">
                      <div className="bg-gray-100 p-2 rounded">
                          <span className="block text-gray-500 text-xs">Total Dist</span>
                          <span className="font-bold">{result.summary.total_distance?.toFixed(2)} km</span>
                      </div>
                      <div className="bg-gray-100 p-2 rounded">
                          <span className="block text-gray-500 text-xs">Vehicles</span>
                          <span className="font-bold">{result.summary.total_vehicles}</span>
                      </div>
                      <div className="bg-gray-100 p-2 rounded col-span-2">
                          <span className="block text-gray-500 text-xs">Compute Time</span>
                          <span className="font-bold">{result.summary.computation_time?.toFixed(4)} s</span>
                      </div>
                  </div>
                )}
             </div>
          )}
        </div>
      </div>

      {/* Map Area */}
      <div className="w-full h-1/2 md:h-full md:w-2/3 bg-gray-200 relative">
         {depot ? (
            <MapView 
                locations={locations} 
                depot={depot} 
                routes={result?.routes || []} 
            />
         ) : (
            <div className="absolute inset-0 flex items-center justify-center text-gray-500">
                Upload data to view map
            </div>
         )}
      </div>
    </div>
  );
}

export default App;
