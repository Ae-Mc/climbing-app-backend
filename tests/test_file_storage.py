import unittest
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from PIL import Image
from starlette.datastructures import Headers

with patch.dict(
    "os.environ",
    SQLALCHEMY_DATABASE_URI="sqlite+aiosqlite:///:memory:",
    MAIL_USERNAME="test",
    MAIL_SMTP_HOST="localhost",
    MAIL_SMTP_PORT="465",
    MAIL_EXTERNAL_APP_PASSWORD="test",
    MINIO_ACCESS_KEY="test",
    MINIO_SECRET_KEY="test",
    SECRET="test",
):
    from climbing.api.api_v2.endpoints.files import add_file
    from climbing.api.deps import FileStorage
    from climbing.core.config import settings


def upload(data, mime):
    return UploadFile(
        file=BytesIO(data), size=len(data), headers=Headers({"content-type": mime})
    )


class FileStorageTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        client = self.enterContext(patch("climbing.api.deps.Minio")).return_value
        self.put = client.put_object
        buffer = BytesIO()
        Image.new("RGB", (4, 4), "red").save(buffer, "PNG")
        self.png = buffer.getvalue()

    def test_save_preserves_even_image_bytes(self):
        file = upload(self.png, "image/png")
        file.file.read(3)
        name = FileStorage().save(file, prefix="originals/")
        self.assertTrue(name.startswith("originals/"))
        self.assertTrue(name.endswith(".png"))
        args = self.put.call_args.kwargs
        self.assertEqual(args["object_name"], name)
        self.assertEqual(args["content_type"], "image/png")
        self.assertEqual(args["data"].read(), self.png)
        self.assertEqual(args["length"], len(self.png))
        self.assertIsNone(args["metadata"])

    def test_missing_size_is_rejected(self):
        file = upload(b"test", "text/plain")
        file.size = None
        with self.assertRaises(HTTPException) as error:
            FileStorage().save(file)
        self.assertEqual(error.exception.status_code, 400)
        self.put.assert_not_called()

    async def test_add_file_preserves_other_files(self):
        path = await add_file(upload(b"hello", "text/plain; charset=utf-8"))
        args = self.put.call_args.kwargs
        self.assertEqual(path, f"{settings.MINIO_BUCKET_NAME}/{args['object_name']}")
        self.assertEqual(args["content_type"], "text/plain; charset=utf-8")
        self.assertEqual(args["data"].read(), b"hello")
        self.assertIsNone(args["metadata"])

    async def test_add_file_compresses_images(self):
        path = await add_file(upload(self.png, "image/png"))
        self.assertTrue(path.endswith(".jpg"))
        args = self.put.call_args.kwargs
        self.assertEqual(args["content_type"], "image/jpeg")
        self.assertIn("immutable", args["metadata"]["Cache-Control"])
        with Image.open(args["data"]) as image:
            self.assertEqual(image.format, "JPEG")

    async def test_invalid_image_is_not_stored_as_a_file(self):
        with self.assertRaises(HTTPException) as error:
            await add_file(upload(b"broken", "image/png"))
        self.assertEqual(error.exception.status_code, 400)
        self.put.assert_not_called()
