"""Rolling re-optimization over the dynamic IP-over-EON dataset.

The solver consumes the generator's CSV output only; it never imports the
generator's code.  Those modules are flat top-level names (``Config``,
``topology_common``, ``traffic_common``, ...) and injecting their directory
into ``sys.path`` would let ``import config`` resolve to the generator's
``Config.py`` on a case-insensitive filesystem.  ``dynamic.genbridge`` loads
them by explicit file location, and only cross-validation tests use it.
"""
