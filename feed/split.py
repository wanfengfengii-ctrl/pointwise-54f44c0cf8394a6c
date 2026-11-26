from catalog.regions import RegionDomain, normalize_regions
from feed.sheets import SheetSplit
from workshop_http import Problem


def parse_split(raw, target, domain=None):
    """Normalize a left/right split against the issued target regions."""
    domain = domain or RegionDomain()
    if not isinstance(raw, dict) or set(raw) != {'left', 'right'}:
        raise Problem(400, 'invalid_split')
    try:
        left = normalize_regions(raw['left'], domain, field='split.left')
        right = normalize_regions(raw['right'], domain, field='split.right')
    except Problem as error:
        raise Problem(400, 'invalid_split', field=error.details.get('field')) from error
    overlap = set(left) & set(right)
    if overlap:
        raise Problem(400, 'split_overlap', regions=sorted(overlap))
    if set(left) | set(right) != set(target):
        raise Problem(400, 'split_target_mismatch', target=list(target))
    return SheetSplit(left, right)
