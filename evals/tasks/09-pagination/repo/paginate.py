def paginate(items, page, per_page):
    start = page * per_page
    pages = len(items) // per_page + 1
    return {
        "items": items[start:start + per_page],
        "page": page,
        "pages": pages,
        "next": page + 1 if page < pages else None,
    }
