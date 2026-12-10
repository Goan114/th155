"""Select unchanged current-version corpus inputs; scores are not behavior coverage."""
import argparse,collections,hashlib,json,struct
from pathlib import Path
from replay_info import read_tracks


def sha(raw):return hashlib.sha256(raw).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--corpus',type=Path,required=True);p.add_argument('--targets',required=True)
    p.add_argument('--min-frames',type=int,default=3000);p.add_argument('--max-frames',type=int,default=9000)
    p.add_argument('--exclude-sha',action='append',default=[]);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();inventory=a.corpus/'inventory.json';raw=inventory.read_bytes();data=json.loads(raw.decode('utf8'));targets=set(a.targets.split(','));versions=collections.Counter();candidates=[]
    for row in data['files']:
        path=a.corpus/row['file'];raw=path.read_bytes();assert sha(raw)==row['sha256'],'Corpus file digest mismatch'
        assert raw[:5]==b'TFRP\0'and len(raw)>=9,'Unknown corpus file format'
        version=struct.unpack_from('<I',raw,5)[0];versions[version]+=1
        if version!=1551210 or row['sha256']in a.exclude_sha:continue
        metadata,tracks=read_tracks(raw)
        if len(tracks)!=2 or not a.min_frames<=max(map(len,tracks))<=a.max_frames:continue
        masters=set(metadata['master_name']);names=masters|set(metadata['slave_name']);gain=names&targets
        if not gain:continue
        edges=[]
        for words in tracks:
            edges.append(sum(bool(word&128)and not(previous&128)for previous,word in zip([0]+words[:-1],words)))
        score=100*(len(gain)+len(masters&targets))+min(sum(edges),80)-max(map(len,tracks))/2000
        candidates.append(dict(path=str(path.resolve()),sha256=row['sha256'],metadata=metadata,track_frames=list(map(len,tracks)),D_edges=edges,target_metadata=sorted(gain),score=score))
    candidates.sort(key=lambda r:(-r['score'],r['sha256']));assert candidates,'No current-version replay matches targets'
    result=dict(scope=__doc__,inventory_sha256=sha(inventory.read_bytes()),files_verified=len(data['files']),version_counts=dict(versions),targets=sorted(targets),min_frames=a.min_frames,max_frames=a.max_frames,
        selected=candidates[0],candidate_count=len(candidates),top_candidates=candidates[:5],tool_sha256=sha(Path(__file__).read_bytes()),replay_parser_sha256=sha(Path(__file__).with_name('replay_info.py').read_bytes()),
        inputs_not_modified=True,playback_or_action_coverage_accepted=False)
    assert not a.output.exists();a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(json.dumps(dict(files_verified=result['files_verified'],versions=dict(versions),top=[dict(masters=r['metadata']['master_name'],slaves=r['metadata']['slave_name'],frames=r['track_frames'],D_edges=r['D_edges'],sha256=r['sha256'])for r in candidates[:5]])))


if __name__=='__main__':main()
