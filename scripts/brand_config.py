"""Find a brand's config file: output/brands/<brand>.md in the user's working folder.

Brand configs live with the run outputs, never in the plugin. `near` is a path
inside the run's output folder, so a custom output folder works too. The demo
brand shipped in knowledge/brands/ is the last resort.
"""
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def candidates(brand, near):
    out, d = [], os.path.abspath(near)
    for _ in range(4):  # output/<project>/_bundle/<id>.md -> output/
        d = os.path.dirname(d)
        out.append(os.path.join(d, "brands", f"{brand}.md"))
    out.append(os.path.join(os.getcwd(), "output", "brands", f"{brand}.md"))
    out.append(os.path.join(ROOT, "knowledge", "brands", f"{brand}.md"))
    return list(dict.fromkeys(out))


def find(brand, near):
    return next((p for p in candidates(brand, near) if os.path.isfile(p)), None)
