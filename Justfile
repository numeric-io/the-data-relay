# Data Relay task runner

[private]
default:
    @just --list --unsorted

# Symlink all relay skills to ~/.claude/skills/ for global access
install-skills:
    mkdir -p ~/.claude/skills
    for skill in ~/vaults/the_data_relay/skills/*/; do \
        name=$(basename "$skill"); \
        if [ -L ~/.claude/skills/"$name" ]; then \
            echo "  skip: $name (already linked)"; \
        else \
            ln -s "$skill" ~/.claude/skills/"$name"; \
            echo "  link: $name"; \
        fi; \
    done

# Remove all relay skill symlinks from ~/.claude/skills/
uninstall-skills:
    for skill in ~/vaults/the_data_relay/skills/*/; do \
        name=$(basename "$skill"); \
        if [ -L ~/.claude/skills/"$name" ]; then \
            rm ~/.claude/skills/"$name"; \
            echo "  unlink: $name"; \
        fi; \
    done

# Interactively review notes in the inbox queue
review:
    @python3 ~/vaults/the_data_relay/meta/scripts/review.py

# List notes in the review queue without opening for review
review-list:
    @python3 ~/vaults/the_data_relay/meta/scripts/review.py --dry-run

# Import Claude Code insights report into insights/
import-insights:
    @python3 ~/vaults/the_data_relay/meta/scripts/import_insights.py

# Commit all changes with a timestamp message and push to remote
commit:
    @git add -A && git commit -m "relay state · $(date '+%Y-%m-%d %H:%M:%S')" && git push

# Show skill audit log statistics
audit-stats:
    @python3 ~/vaults/the_data_relay/meta/scripts/audit_stats.py

# Lint frontmatter across all vault notes
lint:
    @python3 ~/vaults/the_data_relay/meta/scripts/lint.py

# Audit tag usage against tags.md registry
tags:
    @python3 ~/vaults/the_data_relay/meta/scripts/tag_audit.py

# Show vault health dashboard
stats:
    @python3 ~/vaults/the_data_relay/meta/scripts/stats.py

# List currently linked relay skills
list-skills:
    @echo "Linked relay skills:"
    @for skill in ~/vaults/the_data_relay/skills/*/; do \
        name=$(basename "$skill"); \
        if [ -L ~/.claude/skills/"$name" ]; then \
            echo "  ✓ $name"; \
        else \
            echo "  ✗ $name (not linked)"; \
        fi; \
    done
