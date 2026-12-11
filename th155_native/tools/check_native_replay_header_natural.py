"""Cold native title/browser/playback/return with all three header variations.

Reuse frozen inputs and read-only observer; no battle state or outcome writes.
Not a new original-process, GPU or pixel comparison.
"""
import argparse,hashlib,json,re,struct,subprocess,time,zlib
from pathlib import Path
from native_replay_workspace import Lease,PRIVATE
from replay_info import read_tracks

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--assets',type=Path,default=ROOT/'build/prepared-resources')
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker')
    p.add_argument('--source',type=Path,default=ROOT/'artifacts/savedata-merge-final-natural')
    p.add_argument('--driver',type=Path,default=ROOT/'bin/th155-input.exe')
    p.add_argument('--checksum-errors',action='store_true',help='Damage only each header/track checksum; preserve every decoded payload')
    a=p.parse_args();out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
    reference=json.loads((a.source/'report.json').read_text('utf8'));assert reference['passed']
    physical=a.source/'physical.bin';entry=a.source/'entry.nut';replay=a.source/'assets/replay/phase1.rep'
    assert sha(physical)==reference['physical_inputs_sha256']and sha(replay)==reference['replay_sha256']
    fixture=Path(reference['fixture']);assert all(sha(fixture/n)==pin for n,pin in reference['fixture_sha256'].items())
    old=replay.read_bytes();section=struct.unpack_from('<I',old,9)[0];packed=struct.unpack_from('<I',old,13)[0]
    raw=zlib.decompress(old[21:21+packed])+b'ignored-table-tail'
    compressed=zlib.compress(raw);header=struct.pack('<II',len(compressed),len(raw)+16)+compressed+b'ignored-section-tail'
    modified=old[:9]+struct.pack('<I',len(header))+header+old[13+section:]
    if a.checksum_errors:
        modified=bytearray(old);offsets=[13];at=13+section
        count=struct.unpack_from('<I',old,at)[0];at+=4
        for _ in range(count):
            offsets.append(at);at+=8+struct.unpack_from('<I',old,at)[0]
        assert at==len(old)
        for offset in offsets:
            n=struct.unpack_from('<I',old,offset)[0];end=offset+8+n
            packed=old[offset+8:end];raw=zlib.decompress(packed)
            assert raw==zlib.decompress(packed[2:-4],-15)
            modified[end-1]^=0xff
        modified=bytes(modified)
        assert [i for i,(x,y)in enumerate(zip(old,modified))if x!=y]==[offset+7+struct.unpack_from('<I',old,offset)[0]for offset in offsets]
        payloads_preserved=True
    else:payloads_preserved=read_tracks(old)==read_tracks(modified)
    assert payloads_preserved,'Metadata/physical tracks changed'
    (out/'combined-header.rep').write_bytes(modified)
    bank=a.workspace.resolve()/'assets';mutable=[bank/n for n in PRIVATE]+[bank/'replay/phase1.rep']
    before={str(path.relative_to(bank)):path.read_bytes()if path.exists()else None for path in mutable}
    def restore():
        for name,raw in before.items():
            path=bank/name
            assert path.resolve().is_relative_to(bank.resolve())
            if raw is None:
                if path.exists():path.unlink()
            else:
                temp=path.with_name(path.name+'.header-check.tmp');assert not temp.exists()
                temp.write_bytes(raw);temp.replace(path)
    lease=Lease(a.workspace,a.assets);started=time.monotonic()
    try:
        for name in ['system.dat','score.dat']:(bank/name).write_bytes((fixture/name).read_bytes())
        (bank/'battle_host.nut').write_bytes(entry.read_bytes());(bank/'replay/phase1.rep').write_bytes(modified)
        command=[str(a.driver.resolve()),str(bank),str(physical.resolve())]
        run=subprocess.run(command,capture_output=True,timeout=60)
    finally:
        restore();lease.close()
    text=run.stderr.decode('utf8','replace')
    samples={key:re.findall(r'^REPLAY_'+key+r' (.*)$',text,re.M)for key in reference['samples']}
    samples={key:[line.split()for line in lines]for key,lines in samples.items()}
    keys=['RUN','BROWSER','BEGIN','NEXT','TRACK','BATTLE','LIFE','FLOW','RETURN','END','FINISHED','RESULT_BEGIN']
    compared=[key for key in keys if key in reference['samples']]
    frames=reference['physical_frames'];packets=run.stdout.splitlines()
    checks=dict(process=run.returncode==0,no_VM_error=not re.search(r'AN ERROR HAS OCCURRED|CALLSTACK',text),
                all_inputs_completed=packets==[f'REPLAY_STEP {i}'.encode()for i in range(1,frames+1)],
                metadata_and_two_tracks_unchanged=payloads_preserved,
                browser_entered=samples.get('BROWSER')==[['true','1']],
                normal_playback_events_identical=all(samples[key]==reference['samples'][key]for key in compared),
                returned_to_browser_or_title=any(row[1]=='true'or row[2]=='true'for row in samples.get('RETURN',[])),
                private_files_restored=all((bank/name).read_bytes()==raw if raw is not None else not(bank/name).exists()for name,raw in before.items()),
                fixture_unchanged=all(sha(fixture/n)==pin for n,pin in reference['fixture_sha256'].items()))
    (out/'diagnostic-tail.txt').write_bytes(run.stderr[-8192:]if not all(checks.values())else b'')
    report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,frames=frames,track_frames=reference['track_frames'],
                event_groups=compared,event_rows_compared=sum(len(reference['samples'][key])for key in compared),
                exit_code=run.returncode,elapsed_seconds=time.monotonic()-started,command=command,
                driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),observer_sha256=sha(entry),
                physical_sha256=sha(physical),source_replay_sha256=sha(replay),modified_replay_sha256=sha(out/'combined-header.rep'),
                source_report_sha256=sha(a.source/'report.json'),verifier_sha256=sha(Path(__file__)),
                checksum_errors=a.checksum_errors,
                full_resource_banks_copied=0,frame_images=0)
    (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode('utf8'))
    print(json.dumps(dict(passed=report['passed'],checks=checks,frames=frames,event_rows_compared=report['event_rows_compared'])))
    return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
