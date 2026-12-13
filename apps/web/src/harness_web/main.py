"""La página local: API FastAPI más el front compilado (T9.1).

``create_app`` arma la app a partir de un kernel ya construido; ``main`` es el host que la
corre con uvicorn, solo en la dirección local de ``web.host``.
"""

import time
from collections.abc import Awaitable, Callable
from datetime import date
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from harness.config import Settings
from harness.kernel import Kernel
from harness.kernel.app import build_kernel
from harness.kernel.days import DayClosedError


def create_app(kernel: Kernel, dist_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="Command center", version="0.1.0")

    @app.middleware("http")
    async def trace_requests(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        started = time.perf_counter()
        response = await call_next(request)
        # Solo metadatos: nunca cuerpos ni query (pueden llevar notas privadas).
        kernel.trace(
            "web_request",
            path=request.url.path,
            method=request.method,
            status=response.status_code,
            ms=round((time.perf_counter() - started) * 1000),
        )
        return response

    @app.exception_handler(DayClosedError)
    async def day_closed(request: Request, error: DayClosedError) -> JSONResponse:
        return JSONResponse({"detail": "That day is already closed."}, status_code=409)

    @app.get("/api/modules")
    def modules() -> list[dict[str, str]]:
        return [{"name": m.name, "label": m.label} for m in kernel.modules.values()]

    @app.get("/api/today")
    def today() -> dict[str, Any]:
        """El día en curso según el corte de ``day_starts_at``, no la fecha del navegador."""
        day = kernel.days.today()
        return {"day": day, "state": kernel.days.state(day)}

    @app.get("/api/day/{day}")
    def day_state(day: date) -> dict[str, Any]:
        return {"day": day, "state": kernel.days.state(day)}

    # Cada módulo activo aporta sus rutas. Quitarlo de modules: quita sus rutas.
    for name, module in kernel.modules.items():
        router = module.router()
        if router is not None:
            app.include_router(router, prefix=f"/api/{name}", tags=[name])

    if dist_dir is not None and (dist_dir / "index.html").exists():
        _serve_front(app, dist_dir.resolve())
    return app


def _serve_front(app: FastAPI, dist_dir: Path) -> None:
    """Sirve el front compilado. Las rutas del front caen en ``index.html``."""

    @app.get("/{path:path}", include_in_schema=False)
    def front(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(404)
        file = (dist_dir / path).resolve()
        if path and file.is_file() and file.is_relative_to(dist_dir):
            return FileResponse(file)
        return FileResponse(dist_dir / "index.html")


def main() -> None:
    settings = Settings()
    kernel = build_kernel(settings)
    dist_dir = settings.config_dir.parent / "apps" / "web-ui" / "dist"
    web = kernel.config.web
    print(f"Command center on http://{web.host}:{web.port}  (API docs: /docs)")
    uvicorn.run(create_app(kernel, dist_dir), host=web.host, port=web.port)


if __name__ == "__main__":
    main()
