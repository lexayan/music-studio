from fastapi import APIRouter, HTTPException, Query, status

from .. import db as q
from .. import schemas
from ..deps import DB, CurrentUser, Staff, get_or_404

router = APIRouter(prefix="/api/projects", tags=["Проекты"])


def _get_project(db, project_id: int) -> dict:
    row = q.fetch_one(db, "SELECT * FROM v_projects WHERE id = %s", [project_id])
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Проект не найден")
    return row


def _get_track(db, project_id: int, track_id: int) -> dict:
    row = q.fetch_one(db, "SELECT * FROM tracks WHERE id = %s AND project_id = %s", [track_id, project_id])
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Трек не найден")
    return row


@router.get("", response_model=list[schemas.ProjectRead])
def list_projects(
    db: DB,
    _: CurrentUser,
    q_: str | None = Query(default=None, alias="q"),
    status_: schemas.ProjectStatus | None = Query(default=None, alias="status"),
    client_id: int | None = None,
):
    # Optional filters: a NULL parameter switches its condition off.
    return q.fetch_all(
        db,
        """
        SELECT * FROM v_projects
         WHERE (%(q)s::text IS NULL OR title ILIKE '%%' || %(q)s || '%%' OR genre ILIKE '%%' || %(q)s || '%%')
           AND (%(status)s::text IS NULL OR status = %(status)s)
           AND (%(client)s::int IS NULL OR client_id = %(client)s)
         ORDER BY id DESC
        """,
        {"q": q_ or None, "status": status_, "client": client_id},
    )


@router.get("/{project_id}", response_model=schemas.ProjectRead)
def get_project(project_id: int, db: DB, _: CurrentUser):
    return _get_project(db, project_id)


@router.post("", response_model=schemas.ProjectRead, status_code=status.HTTP_201_CREATED, dependencies=[Staff])
def create_project(payload: schemas.ProjectCreate, db: DB):
    get_or_404(db, "clients", payload.client_id, "Клиент")
    return _get_project(db, q.insert(db, "projects", payload.model_dump()))


@router.patch("/{project_id}", response_model=schemas.ProjectRead, dependencies=[Staff])
def update_project(project_id: int, payload: schemas.ProjectUpdate, db: DB):
    if not q.update(db, "projects", project_id, payload.model_dump(exclude_unset=True)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Проект не найден")
    return _get_project(db, project_id)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Staff])
def delete_project(project_id: int, db: DB):
    # Tracks go away with the project (ON DELETE CASCADE); bookings keep project_id = NULL.
    if not q.delete(db, "projects", project_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Проект не найден")


# ---------- tracks (engineers may update track status) ----------

@router.post("/{project_id}/tracks", response_model=schemas.TrackRead, status_code=status.HTTP_201_CREATED)
def add_track(project_id: int, payload: schemas.TrackCreate, db: DB, _: CurrentUser):
    get_or_404(db, "projects", project_id, "Проект")
    track_id = q.insert(db, "tracks", {"project_id": project_id, **payload.model_dump()})
    return _get_track(db, project_id, track_id)


@router.patch("/{project_id}/tracks/{track_id}", response_model=schemas.TrackRead)
def update_track(project_id: int, track_id: int, payload: schemas.TrackUpdate, db: DB, _: CurrentUser):
    _get_track(db, project_id, track_id)
    q.update(db, "tracks", track_id, payload.model_dump(exclude_unset=True))
    return _get_track(db, project_id, track_id)


@router.delete("/{project_id}/tracks/{track_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Staff])
def delete_track(project_id: int, track_id: int, db: DB):
    _get_track(db, project_id, track_id)
    q.delete(db, "tracks", track_id)
