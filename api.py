"""FastAPI server exposing simulation runs for the React UI."""

from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import main as sim

app = FastAPI(title="Resource Allocation Engine", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SimulateBody(BaseModel):
    algorithm: Literal["greedy", "hungarian"] = "greedy"
    seed: int = Field(default=0, ge=0)
    grid_size: int = Field(default=10, ge=4, le=50)
    num_depots: int = Field(default=3, ge=1, le=20)
    num_requests: int = Field(default=10, ge=1, le=50)
    max_turns: int = Field(default=5000, ge=10, le=100000)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/simulate")
def run_simulation(body: SimulateBody):
    result = sim.run_simulation(
        algorithm=body.algorithm,
        seed=body.seed,
        grid_size=body.grid_size,
        num_depots=body.num_depots,
        num_requests=body.num_requests,
        max_turns=body.max_turns,
    )
    df = result["assignment_df"]
    tm = result["truck_metrics"]
    return {
        "turns_used": result["turns_used"],
        "completed": result["completed"],
        "time_exceeded": result["time_exceeded"],
        "stop_reason": result["stop_reason"],
        "algorithm": result["algorithm"],
        "seed": result["seed"],
        "grid_size": result["grid_size"],
        "depots_final": result["depots_final"],
        "requests_remaining": result["requests_remaining"],
        "demand_remaining": result["total_demand_remaining"],
        "assignments": df.to_dict(orient="records") if not df.empty else [],
        "truck_metrics": tm.to_dict(orient="records") if not tm.empty else [],
        "columns": list(df.columns) if not df.empty else [],
    }


@app.post("/api/compare")
def compare_algorithms(body: SimulateBody):
    """Run both algorithms with the same seed for side-by-side metrics."""
    greedy = sim.run_simulation(
        algorithm="greedy",
        seed=body.seed,
        grid_size=body.grid_size,
        num_depots=body.num_depots,
        num_requests=body.num_requests,
        max_turns=body.max_turns,
    )
    hungarian = sim.run_simulation(
        algorithm="hungarian",
        seed=body.seed,
        grid_size=body.grid_size,
        num_depots=body.num_depots,
        num_requests=body.num_requests,
        max_turns=body.max_turns,
    )

    def pack(r):
        df = r["assignment_df"]
        tm = r["truck_metrics"]
        return {
            "turns_used": r["turns_used"],
            "completed": r["completed"],
            "time_exceeded": r["time_exceeded"],
            "stop_reason": r["stop_reason"],
            "assignments": df.to_dict(orient="records") if not df.empty else [],
            "truck_metrics": tm.to_dict(orient="records") if not tm.empty else [],
            "total_grids": int(tm["total_grids_travelled"].sum()) if not tm.empty else 0,
        }

    return {
        "seed": body.seed,
        "grid_size": body.grid_size,
        "greedy": pack(greedy),
        "hungarian": pack(hungarian),
    }
