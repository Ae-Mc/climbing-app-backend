from fastapi import APIRouter, Depends, UploadFile
from fastapi_versionizer import api_version

from climbing.api.deps import FileStorage
from climbing.core import responses
from climbing.core.config import settings
from climbing.core.security import current_user

router = APIRouter()


@api_version(2)
@router.post(
    "",
    description="Возвращает путь к файлу на файловом сервере",
    dependencies=[Depends(current_user)],
    responses={
        **responses.INCOMPLETE_FILE_SENT.docs(),
    },
)
async def add_file(file: UploadFile) -> str:
    if file.content_type is None or file.size is None:
        raise responses.INCOMPLETE_FILE_SENT.exception()
    storage = FileStorage()
    if file.content_type.lower().startswith("image/"):
        filename = storage.save_image(file, prefix="routes_images/")
    else:
        filename = storage.save(file, prefix="routes_images/")
    return f"{settings.MINIO_BUCKET_NAME}/{filename}"
