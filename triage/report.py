"""Write the Top Issues report in Markdown."""
from . import store


def words(label):
    return label.replace("_", " ").capitalize()


def build(db):
    t = store.totals(db)
    lines = ["# Top Issues", "",
             f"- Drives checked: {t['drives']} ({t['skipped']} skipped)",
             f"- Time with steering assist on: {t['engaged_hours']:.1f} hours",
             f"- Events found: {t['events']}",
             f"- No likely cause found: {t['unexplained']}"]
    if t["reviewed"]:
        lines.append(f"- Reviewed by a person: {t['reviewed']}, "
                     f"who agreed with {t['agreed']} suggested causes")
    else:
        lines.append("- Reviewed by a person: none yet, so every cause is only a suggestion")
    lines += ["", "Priority 1 should be looked at first.", "",
              "| Priority | Issue | Likely cause | Events | Drives | Share | Example |",
              "|---|---|---|---|---|---|---|"]
    for r in store.top_issues(db):
        lines.append(f"| {r['priority']} | {words(r['kind'])} | "
                     f"{words(r['suggested_cause'])} | {r['events']} | {r['drives']} | "
                     f"{r['share']}% | #{r['example_id']} |")
    return "\n".join(lines) + "\n"
