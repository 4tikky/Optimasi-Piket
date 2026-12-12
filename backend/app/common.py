from typing import Annotated

from fastapi import Depends, Query, Request

from .auth import Principal, admin, principal, student


def app_state(request: Request):
    return request.app.state


App = Annotated[object, Depends(app_state)]
Admin = Annotated[Principal, Depends(admin)]
User = Annotated[Principal, Depends(principal)]
Student = Annotated[Principal, Depends(student)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=100000)]


def page(db, query, args, limit, offset):
    rows = db.execute(query + " LIMIT %s OFFSET %s", (*args, limit + 1, offset)).fetchall()
    return {
        "items": rows[:limit],
        "limit": limit,
        "offset": offset,
        "next_offset": offset + limit if len(rows) > limit else None,
    }
