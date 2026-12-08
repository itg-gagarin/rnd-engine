"""Integra MBF costing engine - pass ladder checker.
Draft BOM (from the AI reader) -> checks A0-A15 / B1-B8 / C1-C9 -> auto-fixes -> next pass ... until no fixable finding is left.
Every pass, finding and change is logged so a reviewer sees why each line moved."""
__version__ = '1.0.0'
