"""Common REST list parameters (API-02)."""

from typing import Annotated

from fastapi import Depends, Query


def pagination(
    page: Annotated[int, Query(ge=1, description="Page number, starting from 1")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, int]:
    return {"offset": (page - 1) * page_size, "limit": page_size}


Page = Annotated[dict[str, int], Depends(pagination)]
