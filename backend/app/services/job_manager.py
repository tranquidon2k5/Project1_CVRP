import uuid
import time
import asyncio
from enum import Enum
from typing import Dict, Optional, Any
from pydantic import BaseModel
from backend.app.models.common import Solution, CVRPInput
from backend.app.services.heuristics import KMeansGreedySolver
from backend.app.services.genetic_solver import GeneticSolver
from backend.app.services.backtracking_solver import BacktrackingSolver

class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

class JobInfo(BaseModel):
    job_id: str
    status: JobStatus
    created_at: float
    completed_at: Optional[float] = None
    error: Optional[str] = None
    result: Optional[Solution] = None

class JobManager:
    def __init__(self):
        self._jobs: Dict[str, JobInfo] = {}

    def create_job(self) -> str:
        job_id = str(uuid.uuid4())
        self._jobs[job_id] = JobInfo(
            job_id=job_id,
            status=JobStatus.QUEUED,
            created_at=time.time()
        )
        return job_id

    def get_job(self, job_id: str) -> Optional[JobInfo]:
        return self._jobs.get(job_id)

    async def run_job(self, job_id: str, input_data: CVRPInput):
        job = self._jobs.get(job_id)
        if not job:
            return

        print(f"Job {job_id} started.")
        job.status = JobStatus.RUNNING
        
        try:
            # Run solver in a separate thread to not block the event loop
            loop = asyncio.get_event_loop()
            solution = await loop.run_in_executor(None, self._execute_solver, input_data)
            
            job.result = solution
            job.status = JobStatus.COMPLETED
            job.completed_at = time.time()
            print(f"Job {job_id} completed successfully.")
            
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.completed_at = time.time()
            import traceback
            traceback.print_exc()
            print(f"Job {job_id} failed: {e}")

    def _execute_solver(self, input_data: CVRPInput) -> Solution:
        distance_mode = getattr(input_data, 'distance_mode', 'haversine')
        osrm_url = getattr(input_data, 'osrm_url', None)
        
        if input_data.algorithm == "genetic":
            solver = GeneticSolver(input_data, distance_mode=distance_mode, osrm_url=osrm_url)
        elif input_data.algorithm == "backtracking":
            solver = BacktrackingSolver(input_data, distance_mode=distance_mode, osrm_url=osrm_url)
        else:
            solver = KMeansGreedySolver(input_data, distance_mode=distance_mode, osrm_url=osrm_url)
        
        solution = solver.solve()
        
        # Không cần enrich geometry vì frontend chỉ vẽ đường chim bay (nét đứt)
        # để tối ưu tốc độ và tránh rối mắt.
        # if distance_mode == 'osrm':
        #    solution = solver.enrich_routes_with_geometry(solution)
        
        return solution

# Global instance
job_manager = JobManager()

