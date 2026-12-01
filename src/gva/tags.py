"""Asset tag normalisation."""

import re

_TAG = re.compile(r"^\s*([A-Za-z]+)[\s-]*(\d+)\s*$")


def normalize_asset_tag(raw: str) -> str:
    """'ch 2', 'CH2' and 'ch-2' all become 'CH-2'.

    Text that is not letters followed by digits keeps its shape (stripped and
    upper-cased) so an unknown tag stays unknown instead of being guessed.
    """
    match = _TAG.match(raw)
    if match:
        return f"{match.group(1).upper()}-{match.group(2)}"
    return raw.strip().upper()
