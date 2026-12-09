"""Seal small replay evidence before separately removing redundant resource trees.

This command never deletes files. A ready report is emitted only after all
immutable case resources match the shared bank and mutable inputs are copied.
"""
import argparse,hashlib,json,shutil
from pathlib import Path
from native_replay_workspace import ROOT,PRIVATE

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--case',type=Path,action='append',required=True);a=p.parse_args()
 source=a.source.resolve();manifest=json.loads((source/'manifest.json').read_text());cache={};rows=[]
 def sha(path):
  stat=path.stat();key=(stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns)
  if key not in cache:
   with path.open('rb')as f:cache[key]=hashlib.file_digest(f,'sha256').hexdigest()
  return cache[key]
 pin=sha(source/'manifest.json')
 for case in a.case:
  case=case.resolve();assert case.is_relative_to(ROOT/'artifacts');bank=case/'assets';assert bank.is_dir()and not bank.is_symlink()
  assert json.loads((bank/'manifest.json').read_text())==manifest
  for n,h in manifest.items():
   if n not in PRIVATE:assert sha(bank/n)==h,(case,n)
  snapshot=case/'minimal-assets';snapshot.mkdir(exist_ok=True);saved={};total=0;files=list(bank.rglob('*'))
  for path in files:
   if not path.is_file():continue
   assert not path.is_symlink();rel=path.relative_to(bank);n=rel.as_posix()
   if n in manifest and n not in PRIVATE:continue
   if n=='manifest.json':continue
   total+=path.stat().st_size;assert total<32*1024*1024,'Unexpected large unmanifested payload;case retained'
   target=snapshot/rel;target.parent.mkdir(parents=True,exist_ok=True)
   if target.exists():assert sha(target)==sha(path)
   else:shutil.copyfile(path,target)
   saved[n]=sha(target)
  assert 'battle_host.nut'in saved and 'replay/phase1.rep'in saved
  report=dict(ready_for_resource_tree_removal=True,case=str(case),redundant_tree=str(bank),shared_source=str(source),source_manifest_sha256=pin,immutable_resources_verified=len(manifest)-sum(n in PRIVATE for n in manifest),saved_private_files=saved,preserved_root_evidence=['entry.nut','physical.bin','report.json','stdout.txt','stderr.txt'],battle_state_restored=False)
  (case/'resource-compaction.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());rows.append(dict(case=case.name,files_before=sum(x.is_file()for x in files),snapshot_files=len(saved)))
 print(json.dumps(rows));return 0

if __name__=='__main__':main()
