from itertools import groupby
from typing import Any

from application.import_observations.models import Vulnerability_Check
from application.licenses.models import License_Component


def get_dependency_tree(vulnerability_check: Vulnerability_Check) -> dict[str, Any]:
    component_ids: dict[str, int] = {}
    purl_types: dict[str, set[str]] = {}
    dependencies: dict[str, set[str]] = {}
    incomplete = False

    for component_id, name, purl_type, component_dependencies in (
        License_Component.objects.filter(
            product=vulnerability_check.product,
            branch=vulnerability_check.branch,
            origin_service=vulnerability_check.service,
            upload_filename=vulnerability_check.filename,
        )
        .order_by("pk")
        .values_list("pk", "component_name_version", "component_purl_type", "component_dependencies")
        # The dependencies can be large, don't load all of them into memory at once
        .iterator(chunk_size=2000)
    ):
        component_ids.setdefault(name, component_id)
        dependencies.setdefault(name, set())
        # Components with the same name and version can have different ecosystems
        if purl_type:
            purl_types.setdefault(name, set()).add(purl_type)
        if component_dependencies.endswith(" ...") and not _has_all_direct_dependencies(name, component_dependencies):
            incomplete = True
        # The text contains all paths to the component, but only its direct parents are needed here
        for line in component_dependencies.split("\n"):
            parent, _, child = line.partition(" --> ")
            if parent and child == name and parent != name:
                dependencies.setdefault(parent, set()).add(name)

    return {
        "incomplete": incomplete,
        "roots": _get_roots(dependencies),
        "components": {
            name: {
                "id": component_ids.get(name),
                "purl_types": sorted(purl_types.get(name, [])),
                "dependencies": sorted(children, key=_sort_key),
            }
            for name, children in dependencies.items()
        },
    }


def _has_all_direct_dependencies(name: str, clipped_dependencies: str) -> bool:
    # Since release 1.72.0 the direct dependencies are at the beginning. None of them has been cut off,
    # if they are a single block, which is followed by at least one complete line with another dependency.
    # shortcut: older imports are sorted alphabetically and can look the same by chance, then the warning is missing,
    # store a marker during the import if this has to be exact
    lines = clipped_dependencies.split("\n")[:-1]
    return [is_direct for is_direct, _ in groupby(lines, lambda line: line.endswith(f" --> {name}"))] == [True, False]


def _sort_key(name: str) -> tuple[str, str]:
    return name.casefold(), name


def _get_roots(dependencies: dict[str, set[str]]) -> list[str]:
    # Components with dependencies first
    names = sorted(dependencies, key=lambda name: (not dependencies[name], _sort_key(name)))
    children = set().union(*dependencies.values())
    roots = {name for name in names if name not in children}

    reached: set[str] = set()
    for root in roots:
        _reach(root, dependencies, reached)

    # Cycles without a parent can't be reached from a root, one of their components has to become a root
    for name in names:
        if name not in reached:
            reached_from_name: set[str] = set()
            _reach(name, dependencies, reached_from_name)
            # Roots that have been chosen before might only be dependencies of this cycle
            roots -= reached_from_name
            roots.add(name)
            reached |= reached_from_name

    return [name for name in names if name in roots]


def _reach(name: str, dependencies: dict[str, set[str]], reached: set[str]) -> None:
    stack = [name]
    while stack:
        current = stack.pop()
        if current not in reached:
            reached.add(current)
            stack.extend(dependencies[current])
