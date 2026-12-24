from mimetypes import guess_extension
from typing import BinaryIO
from uuid import uuid4

from fastapi import Header, HTTPException, UploadFile, status
from minio import Minio, S3Error

from climbing.core import responses
from climbing.core.config import settings
from climbing.util.images import compress_image


class FileStorage:  # pylint: disable=too-few-public-methods
    """Class for managing file storage"""

    client: Minio

    def __init__(self) -> None:
        self.client = Minio(
            endpoint=settings.MINIO_HOST,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
        )
        if not self.client.bucket_exists(settings.MINIO_BUCKET_NAME):
            self.client.make_bucket(settings.MINIO_BUCKET_NAME)

    def save(self, file: UploadFile, prefix: str = "") -> str:
        """Store the original bytes and return the object name."""
        if file.content_type is None or file.size is None:
            raise responses.INCOMPLETE_FILE_SENT.exception()
        mime_type = file.content_type.partition(";")[0].strip()
        file.file.seek(0)
        return self._put_object(
            filename=f"{prefix}{uuid4().hex}{guess_extension(mime_type) or ''}",
            data=file.file,
            length=file.size,
            content_type=file.content_type,
        )

    def save_image(self, file: UploadFile, prefix: str = "") -> str:
        """Compress an image to JPEG and return the object name."""
        data, length = compress_image(file)
        return self._put_object(
            filename=f"{prefix}{uuid4().hex}.jpg",
            data=data,
            length=length,
            content_type="image/jpeg",
            metadata={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    def _put_object(
        self,
        *,
        filename: str,
        data: BinaryIO,
        length: int,
        content_type: str,
        metadata: dict[str, str] | None = None,
    ) -> str:
        self.client.put_object(
            bucket_name=settings.MINIO_BUCKET_NAME,
            object_name=filename,
            data=data,
            length=length,
            content_type=content_type,
            metadata=metadata,
        )
        return filename

    def remove(self, filename: str) -> None:
        self.client.remove_object(settings.MINIO_BUCKET_NAME, filename)

    def exists(self, filename: str) -> bool:
        try:
            self.client.stat_object(settings.MINIO_BUCKET_NAME, filename)
            return True
        except S3Error:
            return False

    def clear_unlinked(self, prefix: str, white_list: list[str]) -> None:
        for obj in self.client.list_objects(
            bucket_name=settings.MINIO_BUCKET_NAME, prefix=prefix
        ):
            if obj.object_name is not None and obj.object_name not in white_list:
                self.client.remove_object(settings.MINIO_BUCKET_NAME, obj.object_name)


def multipart_form_data(content_type: str = Header(...)):
    """Force request MIME-type to multipart/form-data"""

    if content_type != "multipart/form-data":
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Unsupported media type: {content_type}. It must be multipart/form-data",
        )
