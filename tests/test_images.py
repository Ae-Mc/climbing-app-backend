import unittest
from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image

from climbing.util.images import compress_image


class CompressImageTests(unittest.TestCase):
    def test_downscales_and_encodes_as_jpeg(self):
        image = Image.new("RGB", (4000, 3000), color="blue")
        original = BytesIO()
        image.save(original, format="PNG")
        original_size = original.tell()
        original.seek(0)

        compressed, size = compress_image(
            UploadFile(filename="photo.png", file=original)
        )

        with Image.open(compressed) as result:
            self.assertEqual(result.format, "JPEG")
            self.assertLessEqual(max(result.size), 1600)
        self.assertEqual(size, len(compressed.getvalue()))
        self.assertLess(size, original_size)

    def test_non_image_bytes_raise_bad_request(self):
        upload = UploadFile(
            filename="not-an-image.jpg",
            file=BytesIO(b"these are not image bytes"),
        )

        with self.assertRaises(HTTPException) as error:
            compress_image(upload)

        self.assertEqual(error.exception.status_code, 400)
        self.assertEqual(error.exception.detail, "Invalid image")
