from paginate import paginate

PER_PAGE = 3


def list_articles(articles, page=1):
    """Newest first."""
    newest_first = sorted(articles, key=lambda a: a["date"], reverse=True)
    result = paginate(newest_first, page, PER_PAGE)
    result["items"] = [a["title"] for a in result["items"]]
    return result
