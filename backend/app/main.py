from fastapi import FastAPI

app = FastAPI(title="AgentOps Lab", version="0.1.0")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "agentops-api"}


@app.get("/api/v1/meta", tags=["system"])
def meta() -> dict[str, str]:
    return {
        "project": "AgentOps Lab",
        "stage": "day-1-scaffold",
        "data_boundary": "mock-data-only",
    }
