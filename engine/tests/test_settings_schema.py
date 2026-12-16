"""The platform's copy of the settings ranges (server/engine_settings.schema.ts) must match ladder/settings.py SPEC.
If this fails: python tools/platform/export_settings_schema.py, and commit the file."""
import os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools', 'platform'))


class SchemaTest(unittest.TestCase):
    def test_platform_copy_is_current(self):
        import export_settings_schema as X
        with open(X.OUT, encoding='utf-8') as f:
            self.assertEqual(f.read(), X.text(), 'run: python tools/platform/export_settings_schema.py')


if __name__ == '__main__':
    unittest.main()


class RulesCatalogTest(unittest.TestCase):
    """The platform's rule review list (server/rules_catalog.ts, S5) must match the engine's rules and the rulebook."""
    def test_platform_rules_catalog_is_current(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'platform'))
        import export_rules as X
        with open(X.OUT, encoding='utf-8') as f:
            self.assertEqual(f.read(), X.text(), 'run: python tools/platform/export_rules.py')
