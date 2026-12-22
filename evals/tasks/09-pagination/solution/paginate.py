def paginate(items, page, per_page):
    if page < 1:
        raise ValueError("page must be 1 or higher")
    start = (page - 1) * per_page
    pages = (len(items) + per_page - 1) // per_page
    return {
        "items": items[start:start + per_page],
        "page": page,
        "pages": pages,
        "next": page + 1 if page < pages else None,
    }
