"""Conserver une nouvelle version seulement si le rapport a changé."""

import re
from pathlib import Path


def comparable_report(report):
    """Ignorer les dates d’exécution dans l’en-tête, sans modifier le corps."""
    header, separator, body = report.partition("\n## ")
    transient = ("- ProcessBeginAt: ", "- ProcessEndAt: ", "- Date: ")
    header = "\n".join(line for line in header.splitlines() if not line.startswith(transient))
    return header + separator + body


def save_report(report, *, root, stem, begin):
    """Retourner (chemin, créé), en comparant au dernier rapport du même nom.

    Les versions différentes restent horodatées et ne sont jamais écrasées.
    La comparaison porte sur le rapport rendu, pas sur les octets de la source.
    """
    if not stem or stem in (".", "..") or "/" in stem or "\\" in stem:
        raise ValueError("Nom de sortie invalide")
    identities = Path(root) / "artifacts" / "ingestion" / "identities"
    filename = re.compile(re.escape(stem) + r"_[0-9]{6}\.md")
    candidates = (
        path for path in identities.glob("[0-9]" * 8 + "/*.md")
        if path.is_file() and filename.fullmatch(path.name)
    )
    latest = max(candidates, key=lambda path: (path.parent.name, path.name), default=None)
    if latest is not None and comparable_report(latest.read_text(encoding="utf-8")) == comparable_report(report):
        return latest, False
    output = identities / begin.strftime("%Y%m%d") / f"{stem}_{begin:%H%M%S}.md"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(report)
    return output, True
