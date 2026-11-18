from math import ceil


def page_query(query, page: int, size: int) -> dict:
    total = query.order_by(None).count()
    return {
        "items": query.offset((page - 1) * size).limit(size).all(),
        "total": total,
        "page": page,
        "size": size,
        "pages": max(1, ceil(total / size)),
    }


def page_values(values: list, page: int, size: int) -> dict:
    total = len(values)
    start = (page - 1) * size
    return {
        "items": values[start:start + size],
        "total": total,
        "page": page,
        "size": size,
        "pages": max(1, ceil(total / size)),
    }
