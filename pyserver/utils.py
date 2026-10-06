from dataclasses import fields


def make_default(cls, *args, **kwargs) -> object:
    """Make dataclass with unassigned field"""

    keys = [f.name for f in fields(cls) if f.init]
    kwds = {keys[idx]: arg for (idx, arg) in enumerate(args)}
    kwds.update(kwargs)
    kwds.update({k: None for k in keys if k not in kwds})
    return cls(**kwds)
