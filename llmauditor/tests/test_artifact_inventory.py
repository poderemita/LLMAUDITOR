import importlib.util,os,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('inventory',ROOT/'scripts/inventory_artifacts.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class InventoryTests(unittest.TestCase):
 def test_different_names_same_bytes_are_reported_without_deletion(self):
  with tempfile.TemporaryDirectory(dir=os.environ.get('SKILL_TEST_TMP')) as d:
   root=Path(d)
   for n,raw in [('Book.pdf',b'pdf'),('Other-name.pdf',b'pdf'),('Book-Print.pdf',b'different'),('Book-Corrected.png',b'image')]: (root/n).write_bytes(raw)
   r=mod.inventory(root);self.assertEqual(r['files'],4);self.assertEqual(r['byte_duplicate_groups'],[['Book.pdf','Other-name.pdf']]);self.assertFalse(r['deletion_authorized']);self.assertEqual(len(list(root.iterdir())),4);self.assertIn('Book-Corrected.png',r['filename_review_candidates'])
if __name__=='__main__':unittest.main()
