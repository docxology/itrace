import asyncio
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from ..capture import LiveFrameSample, WebcamSource, native_stderr
from ..study import StudySession, load_manifest
from ..version import __version__
from .capture_service import CaptureService
from .security import install_local_boundary, new_control_token
from .server import FrameSourceFactory
from .study_control import StudyController
from .study_routes import install_study_routes
from .study_workspace import StudyWorkspace

if TYPE_CHECKING:
    from fastapi import FastAPI


def create_study_app(
    *,
    manifest_path: Path,
    output_root: Path,
    camera_index: int = 0,
    frame_source_factory: FrameSourceFactory | None = None,
    backend_logs: bool = False,
) -> "FastAPI":
    from fastapi import FastAPI
    from fastapi.responses import FileResponse, RedirectResponse, Response
    from fastapi.staticfiles import StaticFiles

    manifest = load_manifest(manifest_path)

    def factory(camera: int, limit: int | None) -> Iterable[LiveFrameSample]:
        with native_stderr(backend_logs):
            source = WebcamSource(camera_index=camera, timestamp_origin_s=0.0)
            yield from source.live_frames(max_frames=limit)

    token = new_control_token()

    def build() -> StudyController:
        session = StudySession(manifest, output_root)

        def record(frame: LiveFrameSample, epoch: str, received_s: float) -> None:
            session.capture(frame.capture, epoch, received_s)

        def changed(active: bool, reason: str, error: str | None) -> None:
            epoch = capture.status()["epoch"]
            session.capture_state(active, str(epoch), error or reason)

        capture = CaptureService(frame_source_factory or factory, record, changed)
        return StudyController(manifest, session, capture, token, camera_index)

    controller = StudyWorkspace(build)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        from starlette.concurrency import run_in_threadpool

        stopped = asyncio.Event()

        async def watch_connection() -> None:
            while not stopped.is_set():
                try:
                    await asyncio.wait_for(stopped.wait(), timeout=1)
                except TimeoutError:
                    await run_in_threadpool(controller.expire_connection)

        watcher = asyncio.create_task(watch_connection())
        try:
            yield
        finally:
            stopped.set()
            await watcher
            await run_in_threadpool(controller.stop)

    app = FastAPI(title="iTrace visual study", version=__version__, lifespan=lifespan)
    app.state.study_controller = controller
    assets = Path(__file__).resolve().parent.parent / "web_static"
    app.mount("/static", StaticFiles(directory=assets), name="static")
    install_local_boundary(app, control_token=token, label="study")

    @app.get("/", response_model=None)
    def index() -> RedirectResponse:
        return RedirectResponse("/study")

    @app.get("/study", response_model=None)
    def study_page() -> FileResponse:
        return FileResponse(assets / "study.html")

    @app.get("/sw.js", include_in_schema=False)
    def service_worker() -> Response:
        return Response("", media_type="text/javascript")

    install_study_routes(app, controller)
    return app


def serve_study(
    *,
    manifest_path: Path,
    output_root: Path,
    camera_index: int = 0,
    host: str = "127.0.0.1",
    port: int = 8766,
    backend_logs: bool = False,
) -> None:
    from ..study import StudyError

    if host not in {"127.0.0.1", "::1", "localhost"}:
        raise StudyError("host", "private study server must bind loopback")
    if type(port) is not int or not 1 <= port <= 65535:
        raise StudyError("port", "expected a TCP port from 1 through 65535")
    if type(camera_index) is not int or camera_index < 0:
        raise StudyError("camera", "expected a nonnegative camera index")
    import uvicorn

    app = create_study_app(
        manifest_path=manifest_path,
        output_root=output_root,
        camera_index=camera_index,
        backend_logs=backend_logs,
    )
    uvicorn.run(app, host=host, port=port, log_level="info")
