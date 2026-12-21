import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "web", self.root / "web")
        shutil.copyfile(ROOT / "tool.json", self.root / "tool.json")
        shutil.copyfile(ROOT / "README.md", self.root / "README.md")

    def edit(self, **changes):
        tool = json.loads((self.root / "tool.json").read_text())
        tool.update(changes)
        (self.root / "tool.json").write_text(json.dumps(tool))

    def test_build_is_scoped_to_web_and_escapes_metadata(self):
        (self.root / "private.txt").write_text("must not publish")
        self.edit(title='<img src=x onerror="bad()">')
        build(self.root)
        page = (self.root / "dist/index.html").read_text()
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)
        self.assertNotIn('{{', page)
        self.assertRegex(page, r'href="\./style\.css\?v=[a-f0-9]{16}"')
        self.assertFalse((self.root / "dist/private.txt").exists())
        self.assertTrue((self.root / "dist/.nojekyll").exists())

    def test_assets_share_version_and_change_with_data(self):
        import re
        build(self.root)
        page=(self.root/'dist/index.html').read_text()
        version=re.search(r'app\.mjs\?v=([a-f0-9]{16})',page).group(1)
        app=(self.root/'dist/app.mjs').read_text()
        self.assertIn("'./model.mjs?v="+version+"'",app)
        self.assertIn("'./config.json?v="+version+"'",app)
        build(self.root)
        self.assertEqual(page,(self.root/'dist/index.html').read_text())
        data=next((self.root/'web/data').glob('*.json'))
        data.write_text(data.read_text()+'\n')
        build(self.root)
        self.assertNotIn('app.mjs?v='+version,(self.root/'dist/index.html').read_text())

    def test_reporting_is_scoped_to_initialized_coolcode_tools(self):
        for owner, slug, enabled in [
            ("jsdyer", "coolcode-tool-template", False),
            ("another-owner", "my-tool", False),
            ("jsdyer", "my-tool", True),
        ]:
            with self.subTest(owner=owner, slug=slug):
                self.edit(id=slug, url=f"/{slug}/", source=f"https://github.com/{owner}/{slug}")
                build(self.root)
                page = (self.root / "dist/index.html").read_text()
                self.assertEqual('/assets/tool-metrics.js' in page, enabled)
                self.assertEqual(f'https://coolcode.ca/report/?tool={slug}' in page, enabled)
                self.assertNotIn("{{", page)

    def test_detour_is_indexable_and_expands_with_safe_offline_coverage(self):
        path = self.root / 'web/data/city-prices.json'
        data = json.loads(path.read_text())
        extra = {'id': 'sample', 'city': 'Example </script><img onerror=1>',
                 'prices': {data['edition']: 152.4}}
        data['cities'].append(extra)
        data['cities'].append({'id': 'missing', 'city': 'No current month', 'prices': {}})
        path.write_text(json.dumps(data))
        build(self.root)
        dist = self.root / 'dist'
        page = (dist / 'gas-detour/index.html').read_text()
        url = 'https://coolcode.ca/fuelwindow/gas-detour/'
        self.assertIn(url, (dist / 'sitemap.xml').read_text())
        self.assertIn(f'rel="canonical" href="{url}"', page)
        self.assertIn('/assets/tool-metrics.js', page)
        self.assertIn('application/ld+json', page)
        self.assertIn('href="./gas-detour/"', (dist / 'index.html').read_text())
        self.assertIn('href="./gas-detour/"', (dist / 'city-trip-cost.html').read_text())
        self.assertNotIn('</script><img', page)
        self.assertNotIn('{{', page)
        payload = json.loads(page.split('id="detour-data" type="application/json">')[1].split('</script>')[0])
        averages = payload['groups'][0]['prices']
        self.assertEqual(averages[-1]['city'], extra['city'])
        self.assertFalse(any(r['id'] == 'missing' for r in averages))
        self.assertFalse(any(p['fuel'] == 'furnace' for g in payload['groups'][1:] for p in g['prices']))
        self.assertRegex((dist / 'gas-detour/app.mjs').read_text(), r"'\.\./model\.mjs\?v=[a-f0-9]{16}'")

    def test_nsw_assets_share_a_version_and_have_an_indexed_entry(self):
        build(self.root)
        dist = self.root / 'dist'
        page = (dist/'nsw/index.html').read_text()
        self.assertIn('href="./nsw/"', (dist/'index.html').read_text())
        self.assertIn('https://coolcode.ca/fuelwindow/nsw/', (dist/'sitemap.xml').read_text())
        token = page.split('./app.mjs?v=')[1].split('"')[0]
        self.assertEqual(len(token),16)
        module = (dist/'nsw/app.mjs').read_text()
        for path in ['./model.mjs', '../data/nsw.json', '../api-health.json']:
            self.assertIn(path + '?v=' + token, module)
        self.assertIn('./style.css?v='+token, page)
        self.assertNotIn('api.onegov.nsw.gov.au', module)

    def test_url_matches_tool_id(self):
        self.edit(url="/different/")
        with self.assertRaises(ValueError): metadata(self.root)

    def test_requires_a_source_sentence_and_a_guide_note(self):
        (self.root / "README.md").write_text("# A tool")
        with self.assertRaisesRegex(ValueError, "README note"):
            metadata(self.root)
        self.edit(data_info={"mode": "local", "detail": ""})
        with self.assertRaisesRegex(ValueError, "homepage card"):
            metadata(self.root)

    def test_browser_access_is_explicit(self):
        self.edit(access="install")
        with self.assertRaisesRegex(ValueError, "immediately usable"):
            metadata(self.root)

    def test_failed_build_keeps_existing_output(self):
        build(self.root)
        existing = (self.root / "dist/index.html").read_bytes()
        self.edit(source="javascript:bad()")
        with self.assertRaises(ValueError): build(self.root)
        self.assertEqual((self.root / "dist/index.html").read_bytes(), existing)


if __name__ == "__main__": unittest.main()
