"""Each module reads one public source and turns it into clean data.

Every source is a class that inherits from `morlaco.sources.base.Source`; `registry` lists
them all. The parsing is made of pure functions (no network), tested with sample files.
"""
