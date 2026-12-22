class CycleError(Exception):
    pass


def build_order(deps):
    """Return every package in an order where dependencies come first.

    deps maps a package to the list of packages it depends on.

    - packages that appear only as a dependency are included too
    - whenever several packages could come next, the alphabetically first one is chosen
    - a cycle (including a package that depends on itself) raises CycleError
    - must handle dependency chains with 5000 packages
    - deps is not modified
    """
    order = []

    def visit(package):
        if package in order:
            return
        for d in deps[package]:
            visit(d)
        order.append(package)

    for package in deps:
        visit(package)
    return order
