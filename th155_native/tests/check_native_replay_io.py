"""Round-trip an actual retail replay through native playback and recording APIs.

An independent Python reader verifies metadata and every input word;the saved
track compression must match the original bytes. Header-only files remain
browsable but cannot be loaded as complete playback streams.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from replay_info import read_tracks


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compressed_tracks(raw):
    section, = struct.unpack_from('<I', raw, 9)
    return raw[13+section:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable', type=Path, default=ROOT/'build/native/replay-test.exe')
    parser.add_argument('--summary', type=Path, required=True)
    args = parser.parse_args()
    source = ROOT/'artifacts/roundmatch68.rep'
    raw = source.read_bytes()
    meta, tracks = read_tracks(raw)
    section, = struct.unpack_from('<I', raw, 9)
    with tempfile.TemporaryDirectory(dir=ROOT/'artifacts') as directory:
        work = Path(directory)
        shutil.copyfile(source, work/'original.rep')
        (work/'header-only.rep').write_bytes(raw[:13+section])
        (work/'bad.rep').write_bytes(b'TFRP\0broken')
        script = br'''
local source=NativeReplayHost.Create(),destination=NativeReplayHost.Create();
local header=NativeReplayHost.Load(source,"original.rep",1551210);
if(header==null || NativeReplayHost.Header("bad.rep",1551210)!=null)throw "Replay header contract differs";
if(NativeReplayHost.Header("header-only.rep",1551210)==null || NativeReplayHost.Load(destination,"header-only.rep",1551210)!=null)
 throw "Header-only playback contract differs";
foreach(slot in [0,1]){NativeReplayHost.BeginPlay(source,slot);NativeReplayHost.SetDevice(destination,slot,null);NativeReplayHost.Begin(destination,slot);}
for(local i=0;i<FRAME_COUNT;++i){local row=NativeReplayHost.Next(source);foreach(slot,value in row)NativeReplayHost.Append(destination,slot,value);}
if(!NativeReplayHost.IsFinished(source,0) || !NativeReplayHost.IsFinished(source,1))throw "Replay EOF missing";
if(!NativeReplayHost.Save(destination,"output.rep",1551210,header))throw "Replay save failed";
return "saved";
'''.replace(b'FRAME_COUNT', str(len(tracks[0])).encode())
        (work/'check.nut').write_bytes(script)
        run = subprocess.run([str(args.executable.resolve()), str(work), 'check.nut'],
                             capture_output=True, check=True, timeout=30)
        assert run.stdout == b'saved', run.stdout
        saved = work/'output.rep'
        actual_meta, actual_tracks = read_tracks(saved.read_bytes())
        assert actual_meta == meta and actual_tracks == tracks
        assert compressed_tracks(saved.read_bytes()) == compressed_tracks(raw)
        report = dict(passed=True, scope=__doc__.strip(), source_sha256=sha(source),
                      executable_sha256=sha(args.executable), tracks=len(tracks),
                      compared_words=sum(map(len, tracks)), exact_compressed_track_bytes=True,
                      metadata_values_equal=True, bad_header_rejected=True, header_only_browse_vs_load=True,
                      native_end_flags_verified=True, script_sha256=hashlib.sha256(script).hexdigest(),
                      saved_replay_sha256=sha(saved))
        args.summary.write_text(json.dumps(report, indent=2)+'\n', 'utf8')
    print(f'Replay IO:{report["compared_words"]} original input words and compressed track bytes match;metadata/header/EOF pass')


if __name__ == '__main__':
    main()
