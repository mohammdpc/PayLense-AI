"""Per-user categories. Archiving never deletes historical report associations."""
import sqlite3
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.api.auth import current_user
from app.core.database import db, user_categories

router = APIRouter(prefix="/v1/categories", tags=["categories"])


class CategoryInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)


def cleaned(name: str) -> str:
    value = " ".join(name.strip().split())
    if not value:
        raise HTTPException(422, "Category name cannot be empty")
    return value


@router.get("")
def list_categories(user_id: Annotated[int, Depends(current_user)], include_archived: bool = False):
    with db() as connection:
        return user_categories(connection, user_id, include_archived)


@router.post("", status_code=201)
def create_category(item: CategoryInput, user_id: Annotated[int, Depends(current_user)]):
    with db() as connection:
        try:
            cursor = connection.execute("INSERT INTO categories(user_id,name) VALUES(?,?)",
                                        (user_id, cleaned(item.name)))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Category already exists") from exc
        return {"id": cursor.lastrowid, "name": cleaned(item.name), "active": 1}


@router.patch("/{category_id}")
def update_category(category_id: int, item: CategoryInput, user_id: Annotated[int, Depends(current_user)]):
    with db() as connection:
        try:
            result = connection.execute("UPDATE categories SET name=? WHERE id=? AND user_id=?",
                                        (cleaned(item.name), category_id, user_id))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Category already exists") from exc
        if not result.rowcount:
            raise HTTPException(404, "Category not found")
        return {"id": category_id, "name": cleaned(item.name)}


@router.delete("/{category_id}")
def archive_category(category_id: int, user_id: Annotated[int, Depends(current_user)]):
    with db() as connection:
        result = connection.execute("UPDATE categories SET active=0 WHERE id=? AND user_id=?",
                                    (category_id, user_id))
        if not result.rowcount:
            raise HTTPException(404, "Category not found")
    return {"id": category_id, "active": False}


@router.post("/{category_id}/restore")
def restore_category(category_id: int, user_id: Annotated[int, Depends(current_user)]):
    with db() as connection:
        result = connection.execute("UPDATE categories SET active=1 WHERE id=? AND user_id=?",
                                    (category_id, user_id))
        if not result.rowcount:
            raise HTTPException(404, "Category not found")
    return {"id": category_id, "active": True}
