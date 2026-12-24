"""Regression tests for replacing route images."""

import unittest
from datetime import date
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlmodel import SQLModel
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
    from climbing.crud import route
    from climbing.db.models import Route, RouteImage, RouteUpdate, User


def upload(data):
    return UploadFile(
        file=BytesIO(data),
        filename="photo.png",
        headers=Headers({"content-type": "image/png"}),
    )


class RouteUpdateTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.addAsyncCleanup(self.engine.dispose)
        async with self.engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
        user = User(
            username="author", first_name="Test", last_name="User", sex="male",
            email="author@example.com", hashed_password="test",
        )
        self.fields = dict(
            category="6a", mark_color="blue", description="",
            creation_date=date.today(), author_id=user.id,
        )
        self.old = {"old1.jpg", "old2.jpg"}
        original = Route(name="before", **self.fields)
        original.images = [RouteImage(url=url) for url in self.old]
        self.route_id = original.id
        async with AsyncSession(self.engine) as session:
            session.add(user)
            session.add(original)
            await session.commit()

        self.objects = self.old.copy()
        client = self.enterContext(patch("climbing.api.deps.Minio")).return_value
        client.put_object.side_effect = lambda **kw: self.objects.add(kw["object_name"])
        client.remove_object.side_effect = lambda bucket, key: self.objects.remove(key)
        buffer = BytesIO()
        Image.new("RGB", (8, 8), "blue").save(buffer, "PNG")
        self.png = buffer.getvalue()

    async def update(self, second):
        change = RouteUpdate(
            name="after", images=[upload(self.png), upload(second)], **self.fields
        )
        async with AsyncSession(self.engine, expire_on_commit=False) as session:
            original = await route.get(session, self.route_id)
            await route.update(session, db_entity=original, new_entity=change)

    async def check_state(self, name):
        async with AsyncSession(self.engine) as session:
            saved = await session.get(Route, self.route_id)
            self.assertEqual(saved.name, name)
            urls = (await session.scalars(select(RouteImage.url))).all()
            self.assertCountEqual(urls, self.objects)
            self.assertEqual(len(urls), 2)

    async def test_invalid_second_image_preserves_originals(self):
        with self.assertRaises(HTTPException) as error:
            await self.update(b"broken")
        self.assertEqual(error.exception.status_code, 400)
        self.assertEqual(self.objects, self.old)
        await self.check_state("before")

    async def test_failed_commit_removes_uploads(self):
        with patch.object(AsyncSession, "commit", side_effect=RuntimeError("failed")):
            with self.assertRaisesRegex(RuntimeError, "failed"):
                await self.update(self.png)
        self.assertEqual(self.objects, self.old)
        await self.check_state("before")

    async def test_valid_images_replace_originals(self):
        await self.update(self.png)
        self.assertTrue(self.old.isdisjoint(self.objects))
        await self.check_state("after")
