"""SQL-условия видимости подъёмов."""

from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import col

from climbing.db.models.ascent import Ascent
from climbing.db.models.user import User


def ascent_user_is_tourist(is_tourist: bool) -> ColumnElement[bool]:
    return Ascent.user.has(col(User.is_tourist).is_(is_tourist))
