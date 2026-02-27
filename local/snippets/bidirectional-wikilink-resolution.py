# Bidirectional wikilink resolution
#
# Resolves parent-child relationships from cross-linked Markdown files
# by parsing both top-down (parents list children) and bottom-up
# (children link back to parents), deduplicating via a claimed set.
#
# source: ~/configs/minimal/scripts/relay/status.py
# created: 2026-02-12
# tags: code-design, knowledge-management
#
# When documents cross-reference each other via wikilinks, the links
# aren't always symmetric — a parent might not list all its children
# even though those children link back to it. Resolving only top-down
# misses orphaned entries. Resolving only bottom-up loses the ordering
# the parent intended. Doing both and deduplicating via a "claimed" set
# gives you completeness without duplicates.
#
# The pattern generalizes: any system with manually-maintained
# bidirectional references should assume asymmetry and resolve from
# both sides. This is the graph equivalent of [[the boundary rule]] —
# assert the relationship from two independent code paths.
#
# References:
# - https://tigerbeetle.com/blog/2023-12-27-it-takes-two-to-contract

from dataclasses import dataclass, field


@dataclass
class Entry:
    name: str
    entry_type: str
    links: list[tuple[str, str]] = field(default_factory=list)
    children: list["Entry"] = field(default_factory=list)


def resolve(
    missions: list[Entry],
    operations: list[Entry],
    projects: list[Entry],
    quests: list[Entry],
) -> list[Entry]:
    """Build parent-child tree with bidirectional resolution."""
    mission_by_name = {m.name: m for m in missions}
    op_by_name = {op.name: op for op in operations}
    proj_by_name = {proj.name: proj for proj in projects}

    claimed_ops: set[str] = set()
    claimed_projs: set[str] = set()

    # Pass 1 — top-down: parents list their children.
    for mission in missions:
        for link_file, link_heading in mission.links:
            if link_file == "operations" and link_heading in op_by_name:
                mission.children.append(op_by_name[link_heading])
                claimed_ops.add(link_heading)
            elif link_file == "projects" and link_heading in proj_by_name:
                mission.children.append(proj_by_name[link_heading])
                claimed_projs.add(link_heading)

    # Pass 2 — bottom-up: children that link back to a parent
    # but weren't claimed in pass 1.
    for op in operations:
        if op.name in claimed_ops:
            continue
        for link_file, link_heading in op.links:
            if link_file == "missions" and link_heading in mission_by_name:
                mission_by_name[link_heading].children.append(op)
                claimed_ops.add(op.name)
                break

    for proj in projects:
        if proj.name in claimed_projs:
            continue
        for link_file, link_heading in proj.links:
            if link_file == "missions" and link_heading in mission_by_name:
                mission_by_name[link_heading].children.append(proj)
                claimed_projs.add(proj.name)
                break

    # Pass 3 — quests link to their parent project.
    for quest in quests:
        for link_file, link_heading in quest.links:
            if link_file == "projects" and link_heading in proj_by_name:
                proj_by_name[link_heading].children.append(quest)

    return missions


# Notes:
# - The claimed set is the deduplication mechanism. Without it, an entry
#   listed by its parent AND linking back would appear twice.
# - Pass order matters: top-down first preserves the parent's intended
#   ordering. Bottom-up only adds entries the parent forgot to list.
# - The break in pass 2 assumes single-parent. If entries can belong to
#   multiple parents, remove the break and use claimed to prevent
#   duplicate children within a single parent instead.
