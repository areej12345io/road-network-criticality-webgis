
from collections import deque


def find_short_cycle(data, link, restricted_edges=None):
    """
    Find the shortest alternative path between the endpoints
    of a road, using BFS.

    Parameters
    ----------
    data : GraphData
        Indexed road network.
    link : int
        Edge ID whose endpoints we want to connect.
    restricted_edges : iterable[int], optional
        Edge IDs that cannot be used.

    Returns
    -------
    list[int] | None
        Edge IDs forming the shortest alternative path.
        Returns None if no alternative path exists.
        Returns [] for a self-loop.
    """

    if not 0 <= link < data.number_of_edges:
        raise IndexError(f"Invalid edge ID: {link}")

    start = int(data.eu[link])
    target = int(data.ev[link])

    if start == target:
        return []

    restricted = set(restricted_edges or ())
    restricted.add(link)

    queue = deque([start])

    # node -> (previous node, edge ID)
    parent = {start: None}

    while queue:
        current = queue.popleft()

        for neighbour, edge_id in data.adjacency[current]:

            if edge_id in restricted:
                continue

            if neighbour in parent:
                continue

            parent[neighbour] = (current, edge_id)

            if neighbour == target:
                path = []
                node = target

                while node != start:
                    previous, used_edge = parent[node]
                    path.append(used_edge)
                    node = previous

                path.reverse()
                return path

            queue.append(neighbour)

    return None
