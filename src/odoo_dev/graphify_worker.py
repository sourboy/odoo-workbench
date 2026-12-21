"""Cluster a technical graph supplied over stdin in the optional isolated interpreter."""
import json
import sys


def main():
    from graphify.build import build_from_json
    from graphify.cluster import cluster
    data = json.load(sys.stdin)
    graph = build_from_json(data, directed=True, dedup=False)
    groups = cluster(graph.to_undirected())
    json.dump({k: i for i, members in groups.items() for k in members}, sys.stdout)


if __name__ == "__main__":
    main()
