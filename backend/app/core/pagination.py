DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def get_offset(page: int, page_size: int) -> int:
    """Calculate the database offset for a requested page."""

    return (page - 1) * page_size
