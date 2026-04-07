from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

API_KEY = os.getenv("MEAL_PLANNER_API_KEY", "change-me")
DATA_FILE = Path(os.getenv("MEAL_PLANNER_DATA_FILE", "shopping_lists.json"))

app = FastAPI(title="Meal Planner Alexa Backend", version="0.1.0")


class AddItemRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    item: str = Field(..., min_length=1)


class RemoveItemRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    item: str = Field(..., min_length=1)


class ClearListRequest(BaseModel):
    user_id: str = Field(..., min_length=1)


class ShoppingListResponse(BaseModel):
    user_id: str
    items: List[str]


def load_db() -> dict:
    if not DATA_FILE.exists():
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_db(db: dict) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2, ensure_ascii=False)


def check_api_key(x_api_key: Optional[str]) -> None:
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


def normalize_item(item: str) -> str:
    text = " ".join(item.strip().split())
    return text.lower()


def present_item(item: str) -> str:
    return " ".join(item.strip().split())


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/list", response_model=ShoppingListResponse)
def get_list(
    user_id: str = Query(..., min_length=1),
    x_api_key: Optional[str] = Header(default=None),
) -> ShoppingListResponse:
    check_api_key(x_api_key)
    db = load_db()
    items = db.get(user_id, [])
    return ShoppingListResponse(user_id=user_id, items=items)


@app.post("/api/list/items", response_model=ShoppingListResponse)
def add_item(
    payload: AddItemRequest,
    x_api_key: Optional[str] = Header(default=None),
) -> ShoppingListResponse:
    check_api_key(x_api_key)
    db = load_db()
    items = db.setdefault(payload.user_id, [])

    clean_item = normalize_item(payload.item)
    if clean_item and clean_item not in [normalize_item(i) for i in items]:
        items.append(present_item(payload.item))
        items.sort(key=str.lower)

    save_db(db)
    return ShoppingListResponse(user_id=payload.user_id, items=items)


@app.delete("/api/list/items", response_model=ShoppingListResponse)
def remove_item(
    payload: RemoveItemRequest,
    x_api_key: Optional[str] = Header(default=None),
) -> ShoppingListResponse:
    check_api_key(x_api_key)
    db = load_db()
    items = db.setdefault(payload.user_id, [])

    target = normalize_item(payload.item)
    items = [i for i in items if normalize_item(i) != target]
    db[payload.user_id] = items
    save_db(db)
    return ShoppingListResponse(user_id=payload.user_id, items=items)


@app.post("/api/list/clear", response_model=ShoppingListResponse)
def clear_list(
    payload: ClearListRequest,
    x_api_key: Optional[str] = Header(default=None),
) -> ShoppingListResponse:
    check_api_key(x_api_key)
    db = load_db()
    db[payload.user_id] = []
    save_db(db)
    return ShoppingListResponse(user_id=payload.user_id, items=[])


@app.post("/api/list/import")
def import_items(
    payload: ShoppingListResponse,
    x_api_key: Optional[str] = Header(default=None),
) -> dict:
    check_api_key(x_api_key)
    db = load_db()
    deduped = sorted({present_item(i) for i in payload.items if i.strip()}, key=str.lower)
    db[payload.user_id] = deduped
    save_db(db)
    return {"ok": True, "count": len(deduped)}
