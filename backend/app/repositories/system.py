from pathlib import Path


class SystemRepository:
    """Read-only infrastructure checks; no business data access on Day 2."""

    def __init__(self, project_root: Path | None = None) -> None:
        self.project_root = project_root or Path(__file__).resolve().parents[3]

    def mock_data_available(self) -> bool:
        required = (
            self.project_root / "data" / "mock_runs.json",
            self.project_root / "data" / "mock_trials.json",
            self.project_root / "data" / "mock_logs.json",
        )
        return all(path.is_file() for path in required)
