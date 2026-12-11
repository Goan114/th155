"""Audit original STORY Function cells without replaying or invoking commands."""
import argparse,hashlib,json,re,struct,subprocess,sys,tempfile
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from prepare_native_dialogue import dialogue_sources

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def decode(raw):
    assert raw[:8]==b'TH155ROW';at=8
    def word():
        nonlocal at
        value,=struct.unpack_from('<I',raw,at);at+=4;return value
    cases=[]
    for _ in range(word()):
        rows=[]
        for _ in range(word()):
            cells=[]
            for _ in range(word()):
                n=word();cells.append(raw[at:at+n]);at+=n
            rows.append(cells)
        cases.append(rows)
    assert at==len(raw);return cases
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','assets','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts')
    assert sha(a.game/'th155.exe')=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
    out.mkdir();resources=GameResources(a.game);texts=dialogue_sources(resources)
    mapping_raw=(a.assets/'native-dialogue-files.nut').read_bytes()
    unhex=lambda raw:bytes.fromhex(raw.replace(b'\\x',b'').decode())
    mapping={unhex(k).decode('cp932'):unhex(v).decode().lstrip('/')for k,v in re.findall(rb'\["((?:\\x[0-9a-f]{2})*)"\]="((?:\\x[0-9a-f]{2})*)"',mapping_raw)}
    assert mapping.keys()==texts.keys()
    manifest=json.loads((a.assets/'manifest.json').read_text('utf8'))
    sources={}
    for path,raw in texts.items():
        file=a.assets/mapping[path];assert file.read_bytes()==raw and sha(file)==manifest[mapping[path]]
        sources[path]=dict(file=mapping[path],bytes=len(raw),sha256=sha(file))
    payload=b'TH155CSV'+struct.pack('<I',len(texts))+b''.join(struct.pack('<I',len(raw))+raw for raw in texts.values())
    binaries={name:ROOT/'build/native'/file for name,file in [('original','text-csv-oracle.exe'),('native','text-csv.exe'),('compile','story-function-compile.exe')]}
    # Only newly owned temporary streams are removed. No existing captures or
    # resource banks are changed; final evidence contains no dialogue payloads.
    with tempfile.TemporaryDirectory(prefix='rows-',dir=out)as folder:
        work=Path(folder).resolve();assert work.is_relative_to(out)
        fixture=work/'input.bin';fixture.write_bytes(payload)
        outputs={}
        for name in ['original','native']:
            target=work/(name+'.bin');cmd=[str(binaries[name]),*([str((a.game/'th155.exe').resolve())]if name=='original'else []),str(fixture),str(target)]
            run=subprocess.run(cmd,capture_output=True,timeout=30)
            (out/(name+'.stdout')).write_bytes(run.stdout);(out/(name+'.stderr')).write_bytes(run.stderr)
            assert run.returncode==0,(name,run.returncode,run.stderr)
            outputs[name]=target.read_bytes()
        assert outputs['original']==outputs['native'];rows=decode(outputs['native']);assert len(rows)==len(texts)
        run=subprocess.run([str(binaries['compile']),str(work/'native.bin')],capture_output=True,timeout=30)
        (out/'compile.stdout').write_bytes(run.stdout);(out/'compile.stderr').write_bytes(run.stderr)
        assert run.returncode==0,(run.returncode,run.stderr);compiled=json.loads(run.stdout)
        commands={};calls={};function_rows=0
        for path,table in zip(texts,rows):
            for index,row in enumerate(table):
                if len(row)<2 or row[0]:continue
                name=row[1].decode('ascii');commands[name]=commands.get(name,0)+1
                if name!='Function':continue
                function_rows+=1
                for full in re.findall(rb'([A-Za-z_]\w*(?:\.\w+)*)\s*\(',row[2]):
                    if full in [b'if',b'while',b'for',b'foreach']:continue
                    calls.setdefault(full.decode(),[]).append(dict(path=path,parsed_row=index))
        assert compiled['compiled_Function_cells']==function_rows
        stream_sha=hashlib.sha256(outputs['original']).hexdigest();stream_bytes=len(outputs['original'])
    inventory=ROOT/'artifacts/mamizou-spellA-original-wine/effective-callback-routes-final.json'
    definitions=set()
    for entry in json.loads(inventory.read_text())['sources']:
        raw=resources.read_id(int(entry['id'],16));assert hashlib.sha256(raw).hexdigest()==entry['sha256']
        definitions.update(name.decode('ascii','backslashreplace')for name,lits,ops in Closure(raw).functions if name)
    native_source=b'\n'.join(f.read_bytes()for f in(ROOT/'src').iterdir()if f.suffix in['.h','.cpp','.nut']).decode('ascii','ignore')
    missing=[name for name in calls if name.rsplit('.',1)[-1]not in definitions and name.rsplit('.',1)[-1]not in native_source]
    report=dict(passed=not missing,scope=__doc__,files=len(texts),byte_exact_files=len(sources),function_cells=function_rows,call_tokens=len(calls),calls={name:dict(count=len(places),first=places[0])for name,places in sorted(calls.items())},unresolved_call_tokens=missing,commands=commands,
        original_rows_equal=True,row_stream_sha256=stream_sha,row_stream_bytes=stream_bytes,input_sha256=hashlib.sha256(payload).hexdigest(),compiler=compiled,sources=sources,
        manifest_sha256=sha(a.assets/'manifest.json'),binaries={name:sha(file)for name,file in binaries.items()},parser_source_sha256=sha(ROOT/'src/native_text_csv.h'),verifier_sha256=sha(__file__),definition_inventory_sha256=sha(inventory),production_code_changed=False,
        limits=['Original parser core/trim/row conversion uses host allocation/I/O and recording VM-write hooks in a private mapped image; original resource/language routing and full VM are not executed.',
        'Function cells compile in the current native VM, but their closures are never invoked. No runtime receiver/class/branch acceptance is implied.',
        'Call-token scan is a lexical aid, not an exhaustive call graph. Computed names/aliases and matching-name functions on different receivers are not proved.',
        'This concerns STORY .pl commands, not skeletal stage TAK execution, complete characters, same-Present or pixels.'])
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(json.dumps({key:report[key]for key in ['passed','files','function_cells','call_tokens','unresolved_call_tokens','row_stream_bytes']}))
    return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
