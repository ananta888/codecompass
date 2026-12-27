"""Path-based, mutually exclusive curriculum for the pinned compact Lean source tree."""

from pathlib import PurePosixPath

GROUPS = {
    "analytic": "Lib/Analytic Lib/Weil Lib/SiegelWeil New/SiegelWeil New/Weil New/TwistedHecke",
    "arithmetic": "Lib/ClassField Lib/Adelic Lib/CM Lib/Cyclotomic",
    "algebra": "Lib/General",
    "geometry": "Lib/Cohomology Lib/Shimura New/Curve New/Heights",
    "representations": "Lib/GaloisRep Lib/GLn Lib/DiscreteSeries New/DiscreteSeries New/GaloisRep",
    "local": "Lib/PadicComparison Lib/PadicHodge Lib/LocalGL",
    "construction": "New/Filling New/Lift New/Seesaw New/Exchange New/Patching New/Selmer",
    "final": (
        "New/Endgame New/Core New/Rows New/Columns New/Data "
        "New/Forms New/Trace New/Main.lean Main.lean Statements.lean New/RealPlace"
    ),
}
DOMAINS = tuple(GROUPS)


def domain(path):
    value = PurePosixPath(path)
    if value.is_absolute() or ".." in value.parts or value.suffix != ".lean" or str(value) != path:
        raise ValueError("Invalid source path")
    group = "/".join(value.parts[:2])
    hits = [k for k, v in GROUPS.items() if group in v.split()]
    if len(hits) != 1:
        raise ValueError("Unassigned or ambiguous source " + path)
    return hits[0]
