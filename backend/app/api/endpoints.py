from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from backend.app.utils.csv_parser import parse_csv_to_locations
from backend.app.models.common import Location, CVRPInput, Solution
from backend.app.services.job_manager import job_manager, JobStatus

router = APIRouter()

@router.post("/files/upload")
async def upload_file(file: UploadFile = File(...)):
    if not file.filename.lower().endswith('.csv'):
        raise HTTPException(status_code=400, detail="File must be a CSV")
    
    try:
        contents = await file.read()
        if not contents:
             raise HTTPException(status_code=400, detail="File is empty")

        locations, depot = parse_csv_to_locations(contents)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
        
    return {
        "filename": file.filename,
        "total_locations": len(locations),
        "depot": depot,
        "locations": locations
    }

@router.post("/optimization/solve")
async def solve_cvrp_async(input_data: CVRPInput, background_tasks: BackgroundTasks):
    # Validate
    if not input_data.depot:
        raise HTTPException(status_code=400, detail="Depot is required")
    
    if input_data.num_vehicles < 1:
        raise HTTPException(status_code=400, detail="Number of vehicles must be >= 1")
        
    if input_data.vehicle_capacity <= 0:
        raise HTTPException(status_code=400, detail="Vehicle capacity must be > 0")

    if not input_data.locations:
        raise HTTPException(status_code=400, detail="No locations provided")

    # Create Job
    job_id = job_manager.create_job()
    
    # Start Background Task
    background_tasks.add_task(job_manager.run_job, job_id, input_data)
    
    return {
        "job_id": job_id,
        "status": JobStatus.QUEUED
    }

@router.get("/optimization/jobs/{job_id}")
async def get_job_status(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "job_id": job.job_id,
        "status": job.status,
        "created_at": job.created_at,
        "completed_at": job.completed_at,
        "error": job.error
    }

@router.get("/optimization/jobs/{job_id}/result", response_model=Solution)
async def get_job_result(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status == JobStatus.FAILED:
         raise HTTPException(status_code=400, detail=f"Job failed: {job.error}")

    if job.status != JobStatus.COMPLETED:
        raise HTTPException(status_code=400, detail=f"Job is {job.status}")
    
    if not job.result:
        raise HTTPException(status_code=500, detail="Result is missing")
        
    return job.result
