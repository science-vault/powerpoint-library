import unittest,tempfile,json,zipfile
from pathlib import Path
from build_catalog import build,validate,infer
class CatalogueTests(unittest.TestCase):
 def test_bad_links_and_years(self):
  valid={'title':'Lesson','subject':'Physics','url':'https://example.com/video.mp4','years':[12]}
  validate(valid)
  for change in [{'url':'javascript:alert(1)'},{'url':'https://user:secret@example.com/a'},{'years':[True]},{'years':[13]},{'thumbnail':'data:text/html,unsafe'}]:
   with self.assertRaises(ValueError):validate({**valid,**change})
 def test_folder_inference(self):
  x=infer(Path('resources/Secondary/Physics/Year 12/Electrical circuits/Current.pptx'));self.assertEqual(x['years'],[12]);self.assertEqual(x['subject'],'Physics');self.assertEqual(x['topic'],'Electrical circuits')
 def test_dedup_links_and_empty(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/'resources').mkdir();self.assertEqual(build(r,'video','owner/video-library')['resources'],[])
   b={'title':'Lesson','url':'https://example.com/test.mp4','subject':'Physics','years':[12]}
   for n in ['one','two']:(r/'resources'/f'{n}.json').write_text(json.dumps(b))
   result=build(r,'video','owner/video-library')['resources'];self.assertEqual(len(result),1);self.assertEqual(len(result[0]['alternateSourcePaths']),1);self.assertEqual(result[0]['subjectGroup'],'Science')
 def test_powerpoint_duplicates_merge_without_removing_distinct_editions(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);first=r/'resources/Secondary/Physics/Year 10';second=first.parent/'Year 11'
   for folder in (first,second):folder.mkdir(parents=True)
   (first/'Motion.pdf').write_bytes(b'%PDF-example')
   (second/'Motion copy.pdf').write_bytes(b'%PDF-example')
   (second/'Motion.pdf').write_bytes(b'%PDF-revised')
   link={'title':'Motion link','subject':'Physics','years':[12],'url':'https://example.com/motion'}
   for name in ('first','second'):(first/(name+'.json')).write_text(json.dumps(link))
   (first/'alias.json').write_text(json.dumps({**link,'url':'https://raw.githubusercontent.com/owner/powerpoint-library/main/resources/Secondary/Physics/Year%2011/Motion%20copy.pdf'}))
   rows=build(r,'powerpoint','owner/powerpoint-library')['resources']
   self.assertEqual(len(rows),3)
   file_rows=[row for row in rows if row.get('fileSHA256')]
   self.assertEqual({tuple(row['years']) for row in file_rows},{(10,11,12),(11,)})
   self.assertEqual(sum(len(row.get('alternateSourcePaths',[])) for row in rows),3)
 def test_pptx_metadata_and_sidecar(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);p=r/'resources/Secondary/Physics/Year 12/Forces';p.mkdir(parents=True);f=p/'forces.pptx'
   with zipfile.ZipFile(f,'w') as z:z.writestr('ppt/slides/slide1.xml','<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:sp><p:ph type="title"/><a:t>Forces and motion</a:t></p:sp></p:sld>')
   with zipfile.ZipFile(f,'a') as z:z.writestr('ppt/slides/slide2.xml','<slide/>')
   f.with_suffix('.json').write_text('{"author":"A teacher"}')
   f.with_suffix('.pdf').write_bytes(b'%PDF-test')
   out=build(r,'powerpoint','owner/powerpoint-library')['resources'];self.assertEqual(len(out),1);self.assertEqual(out[0]['title'],'Forces and motion');self.assertEqual(out[0]['slideCount'],2);self.assertEqual(out[0]['author'],'A teacher');self.assertIn('previewUrl',out[0]);self.assertTrue(list((r/'site/assets').glob('*.pdf')))
 def test_metadata_and_lock_files_ignored(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);p=r/'resources/Secondary/Science/Year 07';p.mkdir(parents=True)
   for name in ['._Lesson.pptx','~$Lesson.pptx','._Notes.pdf']:(p/name).write_bytes(b'metadata')
   self.assertEqual(build(r,'powerpoint','owner/powerpoint-library')['resources'],[])
 def test_generic_opening_slide_uses_filename(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);p=r/'resources/Secondary/Physics/Year 09/Electricity';p.mkdir(parents=True);f=p/'Resistance.pptx'
   with zipfile.ZipFile(f,'w') as z:z.writestr('ppt/slides/slide1.xml','<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:sp><p:ph type="title"/><a:t>Do now</a:t></p:sp></p:sld>')
   with zipfile.ZipFile(f,'a') as z:z.writestr('ppt/slides/slide2.xml','<slide/>')
   self.assertEqual(build(r,'powerpoint','owner/powerpoint-library')['resources'][0]['title'],'Resistance')
 def test_uploaded_science_disciplines(self):
  for folder,subject in [('Biology','Biology'),('1_Chemical Science','Chemistry'),('3_Physical Science','Physics'),('Earth and Space Sciences','Earth and Space Science')]:
   value=infer(Path('resources/Secondary/Science/Year 08/Collection')/folder/'Lesson.pptx')
   self.assertEqual(value['subject'],subject);self.assertEqual(value['years'],[8])
 def test_empty_or_invalid_presentations_reported(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);p=r/'resources';p.mkdir()
   (p/'Empty.pptx').write_bytes(b'')
   with zipfile.ZipFile(p/'NoSlides.pptx','w') as z:z.writestr('docProps/core.xml','<root/>')
   self.assertEqual(build(r,'powerpoint','owner/powerpoint-library')['resources'],[])
   self.assertEqual(len(json.loads((r/'site/import-report.json').read_text())['skippedFiles']),2)
 def test_one_slide_and_two_slides_kept(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);p=r/'resources';p.mkdir()
   for name,count in [('One',1),('Two',2)]:
    with zipfile.ZipFile(p/(name+'.pptx'),'w') as z:
     for i in range(1,count+1):z.writestr(f'ppt/slides/slide{i}.xml','<slide/>')
   out=build(r,'powerpoint','owner/powerpoint-library')['resources']
   self.assertEqual([b['title'] for b in out],['One','Two'])
   self.assertEqual(json.loads((r/'site/import-report.json').read_text())['skippedFiles'],[])
 def test_legacy_one_slide_kept(self):
  from unittest.mock import patch
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);p=r/'resources';p.mkdir();(p/'Legacy.ppt').write_bytes(b'legacy')
   with patch('build_catalog.ppt_info',return_value={'slideCount':1}):
    self.assertEqual(len(build(r,'powerpoint','owner/powerpoint-library')['resources']),1)
 def test_pdf_uploaded_with_powerpoint_extension(self):
  for extension in ['.pptx','.ppt']:
   with self.subTest(extension=extension),tempfile.TemporaryDirectory() as d:
    r=Path(d);folder=r/'resources/Secondary/Mathematics/Year 07';folder.mkdir(parents=True)
    source=folder/('Directed numbers worksheet'+extension);payload=b'%PDF-1.4\nvalid-pdf-signature';source.write_bytes(payload)
    rows=build(r,'powerpoint','owner/powerpoint-library')['resources'];self.assertEqual(len(rows),1)
    item=rows[0];self.assertEqual(item['format'],'PDF');self.assertEqual(item['sourcePath'],source.relative_to(r).as_posix())
    self.assertTrue(item['url'].endswith(extension));self.assertTrue(item['previewUrl'].endswith('.pdf'));self.assertEqual(next((r/'site/assets').glob('*.pdf')).read_bytes(),payload)
    self.assertEqual(source.read_bytes(),payload);self.assertEqual(json.loads((r/'site/import-report.json').read_text())['skippedFiles'],[])
if __name__=='__main__':unittest.main()


